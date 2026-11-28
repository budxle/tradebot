import asyncio
import logging
from backend.app.agents.macro_agent import MacroAgent
from backend.app.agents.technical_agent import TechnicalAgent
from backend.app.agents.risk_agent import RiskAgent
from backend.app.core.config import settings

logger = logging.getLogger(__name__)

class Orchestrator:
    def __init__(self):
        self.macro_agent = MacroAgent(settings.XAI_API_KEY)
        self.tech_agent = TechnicalAgent(settings.TECH_AGENT_API_KEY)
        self.risk_agent = RiskAgent(settings.ANTHROPIC_API_KEY)

    async def execute_trading_cycle(self, market_data: dict) -> dict:
        # Run Scout and Tech in parallel
        macro_task = asyncio.to_thread(self.macro_agent.run, market_data)
        tech_task = asyncio.to_thread(self.tech_agent.run, market_data)

        macro_result, tech_result = await asyncio.gather(macro_task, tech_task)

        # Risk Manager
        risk_context = {"macro": macro_result, "tech": tech_result}
        risk_result = self.risk_agent.run(risk_context)

        # Final decision
        final_decision = {
            "macro": macro_result,
            "technical": tech_result,
            "risk": risk_result,
            "timestamp": market_data.get("timestamp")
        }

        logger.info(f"Trading cycle completed: {final_decision['risk']['approved']}")
        return final_decision

orchestrator = Orchestrator()
