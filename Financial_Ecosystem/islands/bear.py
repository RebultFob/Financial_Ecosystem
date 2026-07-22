import random
from .base_island import BaseBot, BaseIsland, get_master_genome_template

class BearBot(BaseBot):
    def __init__(self, genome=None):
        if genome is None:
            # Seed Gen 0 with Bear strategy biases
            genome = get_master_genome_template()
            genome.update({
                'stop_loss_pct': 0.03,            # Tighter stop loss
                'take_profit_pct': 0.06,          # Quicker profit targets
                'rsi_overbought': 60,             # Quick panic exit threshold
                'flat_cash_threshold': 1.5,       # Sits flat when volatility rises
                'position_size_pct': 0.08
            })
        
        super().__init__(genome=genome)
        if genome is None:
            self.lineage = "Bear_Native"

    def generate_signal(self, market_slice) -> str:
        """
        Executes Bear logic: Sell/Short into exhausted bounces during macro downtrends.
        Expects featurized columns: 'sma_50', 'sma_200', 'rsi_14', 'volume_ratio'
        """
        if market_slice.empty:
            return "HOLD"
            
        latest = market_slice.iloc[-1]
        
        # Trend condition: Must be in a macro downtrend
        macro_downtrend = latest['sma_50'] < latest['sma_200']
        
        # SELL (Short) LOGIC: In a downtrend, price bounces to an overbought RSI, supported by volume
        if (macro_downtrend 
            and latest['rsi_14'] > self.genome['rsi_overbought'] 
            and latest['volume_ratio'] > self.genome['volume_multiplier']):
            return "SELL" # For the engine, this opens a short position
            
        # BUY (Cover) LOGIC: The macro trend reversed upwards, OR the asset hit maximum panic (oversold)
        if not macro_downtrend or latest['rsi_14'] < self.genome['rsi_panic_cover']:
            return "BUY"  # For the engine, this covers the short position
            
        return "HOLD"

class BearIsland(BaseIsland):
    def __init__(self, population_size=50):
        super().__init__(name="Bear", population_size=population_size)
        
    def _initialize_population(self):
        return [BearBot() for _ in range(self.population_size)]