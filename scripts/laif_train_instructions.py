"""Rebuild the independent imperative detector from pinned UD English EWT (CC BY-SA 4.0).
CPU only. Requires Python 3.11, PyTorch 2.12.1 and numpy 2.4.6. Never train on assessment files.
"""
import base64
import hashlib
import json
from pathlib import Path
import re
import sys

HASHES = dict(train="fa6b2c9fc048273ee52f9609bcdc5880df366b6b72847e01a353259ea78c2a37",
              dev="ebd876f58675824910a380e1c28145739856a0d595fc44851d577d0e7047f356",
              test="5b5df91ca23677345b941dc58d81617753e0d2d8bee12094e2a25cead3c18973")
SIZE = 8192
WIDTH = 12


def bucket(s):
    value = 2166136261
    for char in s:
        value = ((value ^ ord(char)) * 16777619) & 0xffffffff
    return value % SIZE


def features(text):
    words = re.findall("[a-z]+|[0-9]+|[?!,:.]", text.lower())[:12]
    yield 'bias'
    for i, w in enumerate(words):
        yield f'{min(i, 4)}={w}'
        yield f'{min(i, 3)}:{w[-2:]}'
        yield f'{min(i, 3)};{w[-3:]}'
        if i < 3:
            yield f'{i}/{w[:2]}'
        if i:
            yield words[i-1]+'_'+w
    yield 'n'+str(min(len(words), 6))


def examples(folder, split):
    data = (folder/f'ewt-{split}.conllu').read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[split]:
        raise ValueError('EWT digest mismatch')
    for section in data.decode().split('\n\n'):
        lines = section.splitlines()
        body = next((s[9:] for s in lines if s.startswith('# text = ')), '')
        if not body:
            continue
        tokens = [s.split('\t') for s in lines if s and s[0].isdigit()]
        roots = {t[0] for t in tokens if t[7] == 'root'}
        imperative = any('Mood=Imp' in t[5] and (t[0] in roots or
                         (t[6] in roots and t[7] in ('aux', 'cop'))) for t in tokens)
        yield [bucket(f) for f in features(body)], int(imperative)
        # Structural augmentation on training only. Recast active predicates with an
        # overt complement as subjectless clauses. These are synthetic grammar
        # examples, never evaluation labels or assertions about the original.
        if split != 'train' or imperative:
            continue
        for i, v in enumerate(tokens):
            if v[3]!='VERB' or v[7] not in ('root','xcomp','advcl','conj'):
                continue
            if not any(t[6]==v[0] and t[7] in ('obj','iobj','obl','xcomp','ccomp')
                       for t in tokens[i+1:]):
                continue
            if any(t[6]==v[0] and t[7] in ('nsubj:pass','aux:pass') for t in tokens):
                continue
            if not re.fullmatch(r'[a-z]+',v[2]):
                continue
            tail = [t[1] for t in tokens[i+1:] if t[0].isdigit()]
            command = ' '.join([v[2], *tail])
            if len(tail)>1 and bucket(command)%6==0:
                yield [bucket(f) for f in features(command)], 1


def main(folder, dest):
    import torch as t
    import numpy as np
    t.manual_seed(312)
    t.set_num_threads(2)
    t.use_deterministic_algorithms(True)

    def load(split):
        data = list(examples(folder, split))
        return (t.nn.utils.rnn.pad_sequence([t.tensor(x) for x, _ in data], batch_first=True,
                                            padding_value=SIZE), t.tensor([y for _, y in data]).float())
    x, y = load('train')
    dev, lab = load('dev')
    net = t.nn.Embedding(SIZE+1, WIDTH, padding_idx=SIZE)
    t.nn.init.normal_(net.weight, std=.012)
    net.weight.data[SIZE].zero_()
    head = t.nn.Linear(WIDTH, 1)
    opt = t.optim.AdamW([*net.parameters(), *head.parameters()], lr=.012, weight_decay=.04)
    print('training rows and positives including augmentation', len(x), int(y.sum()))
    best = -1
    for epoch in range(10):
        for idx in t.randperm(len(x)).split(96):
            z = head(t.tanh(net(x[idx]).sum(dim=1))).flatten()
            loss = t.nn.functional.binary_cross_entropy_with_logits(z, y[idx], pos_weight=t.tensor(1.5))
            opt.zero_grad()
            loss.backward()
            opt.step()
        with t.no_grad():
            w = net.weight.detach()
            scale = float(w.abs().max())/127
            quant = (w/scale).round().to(t.int8)
            def predict(data):
                return head(t.tanh(quant[data].float().sum(dim=1)*scale)).flatten()
            values = predict(dev)
            for cut in (-1., -.5, .0, .5, 1., 1.5, 2., 2.5, 3., 3.5, 4.):
                taken = values >= cut
                hits = int(lab[taken].sum())
                # Select on dev F0.75 for advisory candidates.
                score = 1.5625*hits/(int(taken.sum())+.5625*int(lab.sum()))
                if score > best:
                    best = score
                    weights = dict(epoch=epoch+1, size=SIZE, width=WIDTH, scale=scale,
                                   head=head.weight[0].tolist(), bias=float(head.bias.item()), cut=cut,
                                   data=base64.b64encode(quant[:-1].numpy().tobytes()).decode())
    print('dev F0.75', round(best, 4), 'epoch', weights['epoch'], 'cut', weights['cut'])
    test, labels = load('test')
    emb = np.frombuffer(base64.b64decode(weights['data']), dtype=np.int8).reshape(SIZE, WIDTH)
    table = np.vstack([emb, np.zeros((1, WIDTH))])
    values = np.tanh(table[test.numpy()].sum(axis=1)*weights['scale']) @ weights['head'] + weights['bias']
    result = values >= weights['cut']
    print('test sentences, flagged, targets, true positives', len(labels), int(result.sum()),
          int(labels.sum()), int(labels[result].sum()))
    notice = ('// Imperative classifier derived from UD English EWT, CC BY-SA 4.0.\n'
              '// https://github.com/UniversalDependencies/UD_English-EWT/tree/491be069d36e378f67c29f183699eea88308ea42\n'
              '// https://creativecommons.org/licenses/by-sa/4.0/  Changes: annotated sentences to quantized network.\n')
    dest.write_text(notice+'export default '+json.dumps(weights, separators=(',', ':'))+';\n',
                    encoding='utf8', newline='\n')


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
