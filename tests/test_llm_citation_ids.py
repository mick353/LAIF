import unittest

from scripts.laif_llm_citation_ids import MAX_UNIT_BYTES, catalog, resolve, units


class CitationIdsTests(unittest.TestCase):
    def test_headings_sentences_numbered_items_and_decimal_points(self):
        text = '# Heading\r\n\r\n  1. Use section 4.2 at 3.50 units. “Done?”  Next.\n2.1. Record it.'
        spans = [(0, len(text))]
        source_units = units(text, spans)
        expected = ['# Heading', '1. Use section 4.2 at 3.50 units.', '“Done?”', 'Next.', '2.1. Record it.']
        self.assertEqual([text[a:b] for a, b in source_units], expected)
        self.assertEqual(catalog(text, source_units), '\n'.join(f'[{i}] {s}' for i, s in enumerate(expected, 1)))

    def test_identical_wording_resolves_to_its_actual_occurrence(self):
        text = 'Repeated. Repeated.\nHidden from the reader.\nRepeated.'
        cut = text.index('\n')
        spans = [(0, cut), (text.rindex('\n') + 1, len(text))]
        source_units = units(text, spans)
        for index, ((start, end), parent) in enumerate(zip(source_units, (1, 1, 2)), 1):
            found = resolve(text, spans, source_units, index)
            self.assertEqual(found, dict(id=index, passage=parent, start=start, end=end, quote='Repeated.'))
        self.assertEqual(len(source_units), 3)
        self.assertEqual(len({a for a, _ in source_units}), 3)
        self.assertNotIn('Hidden', catalog(text, source_units))
        self.assertEqual(catalog(text, source_units[2:], first_id=3), '[3] Repeated.')
        self.assertEqual(catalog(text, source_units),
                         catalog(text, source_units[:2]) + '\n' + catalog(text, source_units[2:], first_id=3))
        for invalid in (False, '3', 3.0, 0, -1):
            with self.assertRaises(ValueError):
                catalog(text, source_units, first_id=invalid)

    def test_source_offsets_and_hard_limit_on_oversized_unbroken_unicode(self):
        text = '前言。次の行！' + ('界🪶e\u0301' * 150) + '\u2028Tail\twords.'
        source_units = units(text, [(0, len(text))])
        words = [text[a:b] for a, b in source_units]
        self.assertEqual(words[:2], ['前言。', '次の行！'])
        self.assertEqual(words[-1], 'Tail\twords.')
        self.assertGreater(len(words), 4)
        self.assertTrue(all(len(s.encode()) <= MAX_UNIT_BYTES and s.strip() for s in words))
        self.assertEqual(''.join(words), text.replace('\u2028', ''))
        for i, (start, end) in enumerate(source_units, 1):
            self.assertEqual(resolve(text, [(0, len(text))], source_units, i)['quote'], text[start:end])

    def test_adjacent_parent_boundaries_cannot_fuse_units(self):
        text = 'aHEADtailz'
        spans = [(1, 5), (5, 9)]
        self.assertEqual(units(text, spans), spans)
        self.assertEqual(resolve(text, spans, spans, 2)['passage'], 2)
        with self.assertRaisesRegex(ValueError, 'outside'):
            resolve(text, spans, [(4, 6)], 1)

    def test_whitespace_only_and_invalid_ranges(self):
        text = ' \n\t  '
        self.assertEqual(units(text, [(0, len(text))]), [])
        self.assertEqual(catalog(text, []), '')
        for spans in [[(1, 4), (3, 5)], [(True, 2)], [(-1, 2)], [(0, 6)], [(2, 2)]]:
            with self.assertRaises(ValueError):
                units(text, spans)

    def test_accepts_only_a_real_catalogue_id_without_text_search_or_coercion(self):
        text = 'The request is closed.'
        spans = [(0, len(text))]
        source_units = units(text, spans)
        for invalid in (0, -1, 2, True, False, 1.0, '1', 'The request is closed.', 'The request was closed.', None):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                resolve(text, spans, source_units, invalid)


if __name__ == '__main__':
    unittest.main()
