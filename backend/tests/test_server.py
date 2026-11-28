import unittest
from fastapi.testclient import TestClient
from backend.main import app

class TestServerIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_root_endpoint(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["app"], "GoldTrader AI")

    def test_market_live_endpoint(self):
        response = self.client.get("/api/v1/market/live")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("tick", data)
        self.assertIn("account", data)

    def test_market_analysis_endpoint(self):
        response = self.client.get("/api/v1/market/analysis")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("ai_evaluation", data)
        self.assertIn("risk_validation", data)

    def test_signals_endpoint(self):
        response = self.client.get("/api/v1/signals")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsInstance(data, list)

    def test_dashboard_overview_exposes_provenance(self):
        response = self.client.get("/api/v1/dashboard/overview")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("market", data)
        self.assertIn("feed", data["market"])
        self.assertIn("strategy", data)
        self.assertIn("agents", data)
        self.assertEqual(data["research"]["status"], "NO_GO")

    def test_macro_endpoint(self):
        response = self.client.get("/api/v1/macro")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("indicators", data)
        self.assertIn("calendar", data)

    def test_bot_control_endpoint(self):
        response = self.client.post(
            "/api/v1/bot/control", json={"mode": "analysis", "is_running": False}
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["mode"], "analysis")
        self.assertFalse(data["is_running"])

if __name__ == "__main__":
    unittest.main()
