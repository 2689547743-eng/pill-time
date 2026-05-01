import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.rule_engine.blacklist_matcher import Rule, evaluate_medications, match_one_medication


class BlacklistMatcherTests(unittest.TestCase):
    def test_not_suitable_beats_needs_review(self):
        rules = [
            Rule(
                rule_id='blr_00001',
                chemical_name='aspirin',
                product_name=None,
                formulation_keyword=None,
                decision='Needs Review',
                priority=1,
                sources='source_a',
            ),
            Rule(
                rule_id='blr_00002',
                chemical_name='aspirin',
                product_name=None,
                formulation_keyword=None,
                decision='Not Suitable',
                priority=2,
                sources='source_b',
            ),
        ]
        out = match_one_medication('aspirin 75mg tablet', rules)
        self.assertEqual(out['decision'], 'Not Suitable')
        self.assertEqual(out['winning_rule_id'], 'blr_00002')

    def test_exact_specific_match_beats_generic_stronger_decision(self):
        rules = [
            Rule(
                rule_id='blr_00040',
                chemical_name='Abilify 10mg orodispersible tablets',
                product_name=None,
                formulation_keyword=None,
                decision='Not Suitable',
                priority=2,
                sources='BNF',
            ),
            Rule(
                rule_id='blr_00041',
                chemical_name='Abilify 10mg orodispersible tablets (Otsuka Pharmaceuticals (U.K.) Ltd)',
                product_name=None,
                formulation_keyword=None,
                decision='Needs Review',
                priority=1,
                sources='MCA',
            ),
        ]
        out = match_one_medication(
            'Abilify 10mg orodispersible tablets (Otsuka Pharmaceuticals (U.K.) Ltd)',
            rules,
        )
        self.assertEqual(out['decision'], 'Needs Review')
        self.assertEqual(out['winning_rule_id'], 'blr_00041')
        self.assertTrue(out['matched_rules'][0]['exact_match'])

    def test_exact_match_beats_keyword(self):
        rules = [
            Rule(
                rule_id='blr_00010',
                chemical_name=None,
                product_name=None,
                formulation_keyword='tablet',
                decision='Not Suitable',
                priority=2,
                sources='src',
            ),
            Rule(
                rule_id='blr_00011',
                chemical_name='metformin',
                product_name=None,
                formulation_keyword=None,
                decision='Not Suitable',
                priority=2,
                sources='src',
            ),
        ]
        out = match_one_medication('metformin tablet', rules)
        self.assertEqual(out['winning_rule_id'], 'blr_00011')

    def test_chemical_beats_product_on_tie(self):
        rules = [
            Rule(
                rule_id='blr_00100',
                chemical_name=None,
                product_name='metformin',
                formulation_keyword=None,
                decision='Not Suitable',
                priority=2,
                sources='src',
            ),
            Rule(
                rule_id='blr_00101',
                chemical_name='metformin',
                product_name=None,
                formulation_keyword=None,
                decision='Not Suitable',
                priority=2,
                sources='src',
            ),
        ]
        out = match_one_medication('metformin', rules)
        self.assertEqual(out['winning_rule_id'], 'blr_00101')

    def test_source_beats_missing_source_on_tie(self):
        rules = [
            Rule(
                rule_id='blr_00200',
                chemical_name='warfarin',
                product_name=None,
                formulation_keyword=None,
                decision='Needs Review',
                priority=1,
                sources=None,
            ),
            Rule(
                rule_id='blr_00201',
                chemical_name='warfarin',
                product_name=None,
                formulation_keyword=None,
                decision='Needs Review',
                priority=1,
                sources='BNF',
            ),
        ]
        out = match_one_medication('warfarin 5mg tablets', rules)
        self.assertEqual(out['winning_rule_id'], 'blr_00201')

    def test_lexical_rule_id_breaks_last_tie(self):
        rules = [
            Rule(
                rule_id='blr_01000',
                chemical_name='amlodipine',
                product_name=None,
                formulation_keyword=None,
                decision='Needs Review',
                priority=1,
                sources='BNF',
            ),
            Rule(
                rule_id='blr_01001',
                chemical_name='amlodipine',
                product_name=None,
                formulation_keyword=None,
                decision='Needs Review',
                priority=1,
                sources='BNF',
            ),
        ]
        out = match_one_medication('amlodipine', rules)
        self.assertEqual(out['winning_rule_id'], 'blr_01001')

    def test_no_match_is_suitable(self):
        rules = [
            Rule(
                rule_id='blr_00020',
                chemical_name='warfarin',
                product_name=None,
                formulation_keyword=None,
                decision='Not Suitable',
                priority=2,
                sources='src',
            )
        ]
        out = evaluate_medications(['paracetamol'], rules)
        self.assertEqual(out['final_decision'], 'Suitable')
        self.assertEqual(out['results'][0]['decision'], 'Suitable')

    def test_match_log_contains_detailed_hits(self):
        rules = [
            Rule(
                rule_id='blr_02000',
                chemical_name='aspirin',
                product_name=None,
                formulation_keyword='tablet',
                decision='Not Suitable',
                priority=2,
                sources='BNF',
                category='BNF Formulation Incompatibility',
                blacklist_reason='Example reason',
            )
        ]
        out = match_one_medication('aspirin tablet', rules)
        self.assertEqual(len(out['matched_rules']), 1)
        self.assertEqual(out['matched_rules'][0]['matched_field'], 'chemical_name')
        self.assertIn('reason=Example reason', out['explanation'])

    def test_final_decision_aggregates_highest_risk(self):
        rules = [
            Rule(
                rule_id='blr_03000',
                chemical_name='aspirin',
                product_name=None,
                formulation_keyword=None,
                decision='Needs Review',
                priority=1,
                sources='src',
            ),
            Rule(
                rule_id='blr_03001',
                chemical_name='warfarin',
                product_name=None,
                formulation_keyword=None,
                decision='Not Suitable',
                priority=2,
                sources='src',
            ),
        ]
        out = evaluate_medications(['aspirin', 'warfarin'], rules)
        self.assertEqual(out['final_decision'], 'Not Suitable')
        self.assertEqual(out['final_winning_rule_id'], 'blr_03001')

    def test_chemical_match_variants_cover_many_cases(self):
        rule = Rule(
            rule_id='blr_10000',
            chemical_name='metformin',
            product_name=None,
            formulation_keyword=None,
            decision='Not Suitable',
            priority=2,
            sources='BNF',
        )
        variants = [
            'metformin', 'Metformin', 'metformin 500mg', 'metformin tablets', 'metformin tablet',
            'metformin capsules', 'metformin oral tablets', 'metformin modified release', 'metformin mr tablets',
            'generic metformin', 'metformin hydrochloride', 'metformin 850mg tablets', 'metformin 1g tablets',
            'my metformin tablets', 'metformin taken daily', 'metformin 500 mg tablet', 'metformin-brand',
            'METFORMIN', 'metformin film-coated tablets', 'metformin prolonged release',
            'metformin sachets', 'metformin oral solution', 'metformin tablet 500', 'metformin caplets',
            'metformin dose pack', 'metformin tabs', 'metformin medication', 'metformin script',
            'metformin prescription', 'metformin product', 'metformin bottle', 'metformin box',
            'metformin stock', 'metformin pill', 'metformin pills', 'metformin brand x', 'metformin medicine',
            'metformin item', 'metformin medication item', 'metformin 500mg tablet', 'metformin 750mg mr',
            'metformin 1000mg mr', 'metformin white tablet', 'metformin oral med', 'metformin refill',
            'metformin line item', 'metformin treatment', 'metformin drug', 'metformin order', 'metformin pack',
        ]
        for medication in variants:
            with self.subTest(mode='chemical', medication=medication):
                out = match_one_medication(medication, [rule])
                self.assertEqual(out['decision'], 'Not Suitable')
                self.assertEqual(out['winning_rule_id'], 'blr_10000')

    def test_product_match_variants_cover_many_cases(self):
        rule = Rule(
            rule_id='blr_10001',
            chemical_name=None,
            product_name='Calpol SixPlus Suspension',
            formulation_keyword=None,
            decision='Needs Review',
            priority=1,
            sources='BNF',
        )
        variants = [
            'Calpol SixPlus Suspension', 'calpol sixplus suspension', 'my calpol sixplus suspension',
            'Calpol SixPlus Suspension bottle', 'Calpol SixPlus Suspension 200ml',
            'Calpol SixPlus Suspension orange', 'Calpol SixPlus Suspension medicine',
            'Calpol SixPlus Suspension stock', 'Calpol SixPlus Suspension item', 'Calpol SixPlus Suspension order',
            'Need Calpol SixPlus Suspension', 'Calpol SixPlus Suspension refill', 'CALPOL SIXPLUS SUSPENSION',
            'Calpol SixPlus Suspension script', 'Calpol SixPlus Suspension dose', 'Calpol SixPlus Suspension pack',
            'Calpol SixPlus Suspension line', 'Calpol SixPlus Suspension request', 'Calpol SixPlus Suspension child',
            'Calpol SixPlus Suspension at home', 'Calpol SixPlus Suspension under sink', 'Calpol SixPlus Suspension meds',
            'Calpol SixPlus Suspension pending', 'Calpol SixPlus Suspension pharmacy', 'Calpol SixPlus Suspension product',
            'Calpol SixPlus Suspension with spoon', 'Calpol SixPlus Suspension liquid', 'Calpol SixPlus Suspension oral',
            'Calpol SixPlus Suspension from GP', 'Calpol SixPlus Suspension now',
        ]
        for medication in variants:
            with self.subTest(mode='product', medication=medication):
                out = match_one_medication(medication, [rule])
                self.assertEqual(out['decision'], 'Needs Review')
                self.assertEqual(out['winning_rule_id'], 'blr_10001')

    def test_keyword_match_variants_cover_many_cases(self):
        rule = Rule(
            rule_id='blr_10002',
            chemical_name=None,
            product_name=None,
            formulation_keyword='effervescent',
            decision='Not Suitable',
            priority=2,
            sources='BNF',
        )
        variants = [
            'vitamin c effervescent tablets', 'effervescent aspirin', 'calcium effervescent tablets',
            'effervescent product', 'orange effervescent tablets', 'effervescent meds', 'effervescent line item',
            'effervescent stock', 'effervescent medicine', 'effervescent tablets 500mg', 'effervescent option',
            'effervescent formulation', 'need effervescent tablets', 'effervescent oral dose', 'effervescent refill',
            'effervescent sachet', 'effervescent request', 'effervescent pack', 'effervescent item', 'effervescent bottle',
            'effervescent soluble tablets', 'effervescent order', 'effervescent script', 'effervescent medication',
            'effervescent candidate', 'effervescent treatment', 'effervescent supply', 'effervescent pharmacy',
            'effervescent pain relief', 'effervescent daily use',
        ]
        for medication in variants:
            with self.subTest(mode='keyword', medication=medication):
                out = match_one_medication(medication, [rule])
                self.assertEqual(out['decision'], 'Not Suitable')
                self.assertEqual(out['winning_rule_id'], 'blr_10002')

    def test_negative_boundary_cases_cover_many_cases(self):
        rule = Rule(
            rule_id='blr_10003',
            chemical_name='warfarin',
            product_name='Calpol SixPlus Suspension',
            formulation_keyword='effervescent',
            decision='Not Suitable',
            priority=2,
            sources='BNF',
        )
        negatives = [
            'paracetamol', 'ibuprofen', 'plain tablets', 'capsules', 'saline nasal spray', 'blood pressure cuff',
            'thermometer', 'vitamin d drops', 'insulin pen needle', 'ointment', 'cream', 'eye drops', 'soap', 'water',
            'glucose monitor', 'bandage', 'syringe', 'lancets', 'face mask', 'pill organizer', 'dosette box', 'inhaler',
            'nasal rinse', 'sunscreen', 'toothpaste', 'mouthwash', 'contact lens solution', 'shampoo', 'conditioner',
            'hand wash', 'cotton wool', 'plasters', 'gauze', 'thermos flask', 'tea bags', 'coffee', 'biscuits', 'milk',
            'bread', 'rice', 'pasta', 'lentils', 'soap refill', 'dishwasher tablets', 'printer ink', 'paper', 'notebook',
            'charger', 'extension cable', 'tissues',
        ]
        for medication in negatives:
            with self.subTest(mode='negative', medication=medication):
                out = match_one_medication(medication, [rule])
                self.assertEqual(out['decision'], 'Suitable')
                self.assertIsNone(out['winning_rule_id'])


if __name__ == '__main__':
    unittest.main()
