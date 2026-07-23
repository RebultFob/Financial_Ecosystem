import copy
from islands.base_island import BaseBot

class CouncilBot(BaseBot):
    def __init__(self, specialist_champions: dict, initial_capital=100000.0):
        super().__init__(genome=None, initial_capital=initial_capital)
        # Store specialists as (name, bot instance) tuples
        self.specialists = [(name, copy.deepcopy(bot)) for name, bot in specialist_champions.items()]
        self.lineage = "The_Council"
        
        # Majority threshold (e.g., 3 out of 5)
        self.majority_threshold = (len(self.specialists) // 2) + 1
        
        # Track the active vote breakdown for the current step
        self.current_vote_breakdown = {}
        
        # Initialize specialized trade log
        self.trade_log = []

    def _evaluate_entry_chromosomes(self, market_slice) -> str:
        """
        Polls specialized champions. Logs individual votes to build democratic consensus.
        """
        buy_votes = 0
        voters = []
        abstainers = []
        
        for name, champ in self.specialists:
            signal = champ._evaluate_entry_chromosomes(market_slice)
            if signal == "BUY":
                buy_votes += 1
                voters.append(name)
            else:
                abstainers.append(name)
                
        # Cache the current vote breakdown
        self.current_vote_breakdown = {
            "buy_votes": buy_votes,
            "voters": voters,
            "abstainers": abstainers
        }
        
        if buy_votes >= self.majority_threshold:
            return "BUY"
            
        return "HOLD"

    def record_council_trade(self, action, price, shares, date):
        """
        Custom trade logging function that bundles execution data 
        with the Council's voting breakdown.
        """
        trade_record = {
            "date": date,
            "action": action,
            "price": price,
            "shares": shares,
            "buy_votes": self.current_vote_breakdown.get("buy_votes", 0),
            "voters": self.current_vote_breakdown.get("voters", []),
            "abstainers": self.current_vote_breakdown.get("abstainers", [])
        }
        self.trade_log.append(trade_record)
        return trade_record