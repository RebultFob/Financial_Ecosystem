import random
from .base_island import BaseBot, BaseIsland, get_master_genome_template

class FoxBot(BaseBot):
    def __init__(self, genome=None, initial_capital=100000.0):
        if genome is None:
            genome = get_master_genome_template()
            # Gen 0 Bias: High volume spike dependence and rapid profit-taking
            genome['volume_multiplier'] = round(random.uniform(2.5, 5.5), 2)
            genome['evolved_take_profit'] = round(random.uniform(0.04, 0.10), 4)
            
        super().__init__(genome=genome, initial_capital=initial_capital)
        self.lineage = "Fox-Native"

class FoxIsland(BaseIsland):
    def __init__(self, population_size=50):
        super().__init__(name="Fox", population_size=population_size)
        
    def _initialize_population(self):
        return [FoxBot() for _ in range(self.population_size)]