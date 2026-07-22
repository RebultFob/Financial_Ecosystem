import random
from .base_island import BaseBot, BaseIsland, get_master_genome_template

class BearBot(BaseBot):
    def __init__(self, genome=None, initial_capital=100000.0):
        if genome is None:
            genome = get_master_genome_template()
            # Gen 0 Bias: Conservative risk settings and shorter holding targets
            genome['evolved_stop_loss'] = round(random.uniform(0.015, 0.035), 4)
            genome['evolved_max_holding_bars'] = random.randint(10, 40)
            genome['rsi_overbought'] = random.randint(55, 70)
            
        super().__init__(genome=genome, initial_capital=initial_capital)
        self.lineage = "Bear-Native"

class BearIsland(BaseIsland):
    def __init__(self, population_size=50):
        super().__init__(name="Bear", population_size=population_size)
        
    def _initialize_population(self):
        return [BearBot() for _ in range(self.population_size)]