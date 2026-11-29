import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class IdentityDashboardTests(unittest.TestCase):
    def test_simulated_step_up_and_persona_navigation(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py')).run(timeout=30)
        app.radio[0].set_value('Smart ID · Prototype identité').run(timeout=30)
        self.assertFalse(app.exception)
        app.radio[1].set_value('Connexion').run()
        next(w for w in app.selectbox if w.label == 'Risque simulé').set_value('Moyen')
        next(b for b in app.button if b.label == 'Continuer avec le fournisseur').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.radio[1].value, 'MFA')
        next(w for w in app.selectbox if w.label == 'Méthode de vérification simulée').set_value('OTP').run()
        next(w for w in app.text_input if w.label == 'Code synthétique').set_value('123456')
        next(b for b in app.button if b.label == 'Confirmer la vérification simulée').click().run()
        self.assertTrue(any('Vérification synthétique réussie' in message.value for message in app.success))
        next(w for w in app.selectbox if w.label == 'Persona de démonstration').set_value('Utilisateur').run()
        self.assertFalse(app.exception)
        self.assertNotIn('Politiques', app.radio[1].options)
        app.radio[1].set_value('Récupération').run()
        self.assertFalse(app.exception)
