import random
from .base_island import BaseBot, BaseIsland, get_master_genome_template

class TurtleBot(BaseBot):
    def __init__(self, genome=None, initial_capital=100000.0):
        if genome is None:
            genome = get_master_genome_template()
            # Gen 0 Bias: Longer breakout windows and extended holding limits for trends
            genome['breakout_window'] = random.randint(30, 60)
            genome['evolved_max_holding_bars'] = random.randint(50, 150)
            
        super().__init__(genome=genome, initial_capital=initial_capital)
        self.lineage = "Turtle-Native"

class TurtleIsland(BaseIsland):
    def __init__(self, population_size=50):
        super().__init__(name="Turtle", population_size=population_size)
        
    def _initialize_population(self):
        return [TurtleBot() for _ in range(self.population_size)]