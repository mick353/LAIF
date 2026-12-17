"""Reproduce the windowed syntactic tagger. CPU, pinned EWT only. See OPEN_READING.md."""
import base64
import hashlib
import json
from pathlib import Path
import sys

from laif_train_instructions import HASHES

SIZE = 16384
LABELS = ['other', 'noun', 'subject', 'patient', 'verb', 'participle',
          'command', 'preposition', 'modifier', 'auxiliary', 'agent', 'base']


def bucket(s):
    value = 2166136261
    for c in s:
        value = ((value ^ ord(c)) * 16777619) & 0xffffffff
    return value % SIZE


def encode(word, i):
    w = word.lower()
    shape = 'A' if word[:1].isupper() else 'a' if word[:1].islower() else '0'
    return [bucket(k) for k in ('w'+w, 'p'+w[:2], 't'+w[-2:], 's'+w[-3:],
                                'x'+shape+str(min(len(w), 7)), 'i'+str(min(i, 4)))]


def syntax(t):
    pos, fine, attrs, dep = t[3], t[4], t[5], t[7]
    if 'Mood=Imp' in attrs:
        return 'command'
    if dep == 'obl:agent':
        return 'agent'
    if dep.startswith('nsubj'):
        return 'patient' if ':pass' in dep else 'subject'
    if pos == 'VERB':
        return 'participle' if fine == 'VBN' else 'base' if fine == 'VB' else 'verb'
    if pos in ('NOUN', 'PROPN', 'PRON'):
        return 'noun'
    if pos == 'AUX':
        return 'auxiliary'
    if pos in ('ADP', 'SCONJ'):
        return 'preposition'
    if pos in ('ADJ', 'ADV'):
        return 'modifier'
    return 'other'


def examples(root, split):
    raw = (root/f'ewt-{split}.conllu').read_bytes()
    if hashlib.sha256(raw).hexdigest() != HASHES[split]:
        raise ValueError('Incorrect treebank revision')
    for block in raw.decode().split('\n\n'):
        rows = [line.split('\t') for line in block.splitlines() if line.split('\t')[0].isdigit()]
        if rows:
            yield ([encode(t[1], i) for i, t in enumerate(rows)],
                   [LABELS.index(syntax(t)) for t in rows])


def main(root, path):
    import torch as t
    from torch import nn
    t.manual_seed(20261217)
    t.set_num_threads(4)
    t.use_deterministic_algorithms(True)

    def batches(split):
        pairs = sorted(examples(root, split), key=lambda p: len(p[0]))
        for i in range(0, len(pairs), 72):
            xs, ys = zip(*pairs[i:i+72])
            pad = nn.utils.rnn.pad_sequence
            yield (pad([t.tensor(a) for a in xs], True, SIZE),
                   pad([t.tensor(a) for a in ys], True, -100))

    train = list(batches('train'))
    dev = list(batches('dev'))
    emb = nn.Embedding(SIZE+1, 24, padding_idx=SIZE)
    nn.init.normal_(emb.weight, std=.10)
    emb.weight.data[SIZE].zero_()
    layers = nn.ModuleList([nn.Conv1d(24, 40, 5, padding=2),
                            nn.Conv1d(40, 32, 5, padding=2),
                            nn.Conv1d(32, len(LABELS), 3, padding=1)])
    model = nn.ModuleList([emb, layers])

    def forward(x):
        mask = (x[:, :, 0] != SIZE).unsqueeze(1)
        h = emb(x)
        if model.training:
            # Hide individual lexical features so unseen words retain context.
            h = nn.functional.dropout(h, .14)
            h[:, :, 0, :] *= (t.rand(*h.shape[:2], 1) > .20)
        h = h.sum(2).transpose(1, 2)
        for layer in layers[:-1]:
            h = t.tanh(layer(h)) * mask
        return layers[-1](h)

    def quantize():
        table = emb.weight.detach()
        scale = table.abs().max().item()/127
        q = (table/scale).round().to(t.int8)
        emb.weight.copy_(q.float()*scale)
        return q, scale

    def measure(data):
        model.eval()
        scores, targets = [], []
        correct = total = 0
        for x, y in data:
            logits = forward(x)
            scores.append(logits.softmax(1)[:, 6, 0])
            targets.append(y[:, 0] == 6)
            correct += (logits.argmax(1) == y).sum().item()
            total += (y >= 0).sum().item()
        return t.cat(scores), t.cat(targets), correct, total

    opt = t.optim.AdamW(model.parameters(), lr=.006)
    best = -1
    for epoch in range(10):
        model.train()
        for i in t.randperm(len(train)).tolist():
            x, y = train[i]
            loss = nn.functional.cross_entropy(forward(x), y)
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 2.)
            opt.step()
        with t.no_grad():
            original = emb.weight.clone()
            q, scale = quantize()
            scores, gold, correct, total = measure(dev)
            for cut in [.15, .25, .35, .45, .55, .65, .75, .85]:
                take = scores >= cut
                f1 = 2*int((take & gold).sum())/(int(take.sum())+int(gold.sum()))
                quality = f1 + correct/total
                if quality > best:
                    best = quality
                    weights = dict(epoch=epoch+1, cut=cut, labels=LABELS, size=SIZE, width=24,
                                   scale=scale, data=base64.b64encode(q[:-1].numpy().tobytes()).decode(),
                                   layers=[dict(weight=m.weight.tolist(), bias=m.bias.tolist()) for m in layers])
            emb.weight.copy_(original)
            print('epoch', epoch+1, 'dev accuracy', round(correct/total, 4), 'best', weights['epoch'], weights['cut'], flush=True)
    with t.no_grad():
        emb.weight[:-1].copy_(t.frombuffer(bytearray(base64.b64decode(weights['data'])),
                                          dtype=t.int8).view(SIZE, 24).float()*weights['scale'])
        for m, p in zip(layers, weights['layers']):
            m.weight.copy_(t.tensor(p['weight']))
            m.bias.copy_(t.tensor(p['bias']))
        scores, gold, correct, total = measure(batches('test'))
        take = scores >= weights['cut']
        print('test tags correct/total', correct, total, 'first command TP/predicted/reference',
              int((take & gold).sum()), int(take.sum()), int(gold.sum()))
    notice = ('// Syntactic tagger derived from UD English EWT contributors, CC BY-SA 4.0.\n'
              '// https://github.com/UniversalDependencies/UD_English-EWT/tree/491be069d36e378f67c29f183699eea88308ea42\n'
              '// https://creativecommons.org/licenses/by-sa/4.0/  Changes: compressed labels and trained CNN.\n')
    path.write_text(notice+'export default '+json.dumps(weights, separators=(',', ':'))+';\n',
                    encoding='utf8', newline='\n')


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
