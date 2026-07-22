import random
from .base_island import BaseBot, BaseIsland, get_master_genome_template

class BullBot(BaseBot):
    def __init__(self, genome=None, initial_capital=100000.0):
        if genome is None:
            genome = get_master_genome_template()
            # Gen 0 Bias: Tighter fast-trend and aggressive momentum parameters
            genome['fast_ma_period'] = random.randint(5, 10)
            genome['slow_ma_period'] = random.randint(25, 45)
            genome['rsi_oversold'] = random.randint(28, 38)
            
        super().__init__(genome=genome, initial_capital=initial_capital)
        self.lineage = "Bull-Native"

class BullIsland(BaseIsland):
    def __init__(self, population_size=50):
        super().__init__(name="Bull", population_size=population_size)
        
    def _initialize_population(self):
        return [BullBot() for _ in range(self.population_size)]