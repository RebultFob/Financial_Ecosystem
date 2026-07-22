class CapitalAllocator:
    def __init__(self, min_floor_pct=0.10, base_survival_weight=0.01, max_drawdown_limit=-0.15):
        """
        min_floor_pct: Base allocation for surviving islands.
        base_survival_weight: Score padding to prevent zero-division.
        max_drawdown_limit: NEW - If an island loses more than this (e.g., -15%), its floor drops to 0%.
        """
        self.min_floor_pct = min_floor_pct
        self.base_survival_weight = base_survival_weight
        self.max_drawdown_limit = max_drawdown_limit

    def allocate(self, island_results: dict, initial_capital: float) -> dict:
        """
        island_results: A dictionary of final capital amounts from the validator.
        Example: {'Bull': 115000, 'Bear': 98000, 'Turtle': 80000}
        Returns: A dictionary of weights summing to 1.0 (may include 'Cash_Reserve').
        """
        weights = {}
        returns = {name: (final_cash / initial_capital) - 1.0 for name, final_cash in island_results.items()}
        
        # 1. Apply Conditional Floor Logic (The Kill Switch)
        total_floor_allocation = 0.0
        eligible_islands = []
        
        for name, ret in returns.items():
            if ret <= self.max_drawdown_limit:
                # Critical failure: Cut them off completely to stop the bleeding
                weights[name] = 0.0 
            else:
                # Still viable: Grant the minimum survival floor
                weights[name] = self.min_floor_pct
                total_floor_allocation += self.min_floor_pct
                eligible_islands.append(name)
        
        # Safety fallback if floors exceed 100% of capital
        if total_floor_allocation >= 1.0:
            equal_weight = 1.0 / len(eligible_islands)
            return {name: round(equal_weight, 4) for name in eligible_islands}
            
        remaining_capital_pool = 1.0 - total_floor_allocation
        
        # 2. Evaluate Performance of Survivors
        positive_scores = {}
        for name in eligible_islands:
            ret = returns[name]
            if ret > 0:
                positive_scores[name] = ret + self.base_survival_weight
            else:
                # Not dead, but negative. Give them base weight only.
                positive_scores[name] = self.base_survival_weight
                
        total_score = sum(positive_scores.values())
        any_profitable = any(returns[name] > 0 for name in eligible_islands)
        
        # 3. Distribute Remaining Capital or Retreat to Cash
        if any_profitable and total_score > 0:
            # Normal distribution: feed the winners
            for name, score in positive_scores.items():
                performance_share = (score / total_score) * remaining_capital_pool
                weights[name] = round(weights[name] + performance_share, 4)
        else:
            # NEW: The "Sit on Cash" Fallback
            # If NO ONE is generating positive returns, don't force capital into a bad market.
            # Everyone viable keeps their bare minimum floor, and the rest goes to cash.
            weights['Cash_Reserve'] = round(remaining_capital_pool, 4)
            
        return weights