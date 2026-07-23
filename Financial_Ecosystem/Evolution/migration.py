import copy
from .heritage import LineageTracker

class RingMigration:
    def __init__(self, migration_rate=0.05):
        """
        migration_rate: Percentage of an island's population to migrate.
        At 50 bots and 0.05 rate, the top 2 elites migrate.
        """
        self.migration_rate = migration_rate
        
        # The directed ring topology: Key (Source) -> Value (Destination)
        self.topology = {
            "Bull": "Bear",
            "Bear": "Turtle",
            "Turtle": "Scout",
            "Scout": "Fox",
            "Fox": "Apex",
            "Apex": "Bull"
        }

    def execute_migration(self, islands_dict: dict):
        """
        Executes a simultaneous ring migration across all active islands.
        islands_dict expects: {'Bull': bull_island_instance, 'Bear': bear_island_instance, ...}
        """
        clones_to_move = {}

        # Phase 1: Identify champions, clone them, and tag them
        for source_name, target_name in self.topology.items():
            if source_name not in islands_dict or target_name not in islands_dict:
                continue
                
            source_island = islands_dict[source_name]
            num_to_migrate = max(1, int(source_island.population_size * self.migration_rate))
            
            # Sort source population by fitness (Descending / Highest first)
            source_island.population.sort(key=lambda x: x.fitness_score, reverse=True)
            
            # Select elites and perform a deep copy so the original stays home
            elites = source_island.population[:num_to_migrate]
            clones = [copy.deepcopy(bot) for bot in elites]
            
            for clone in clones:
                # Update heritage tag to reflect the move
                clone.lineage = LineageTracker.tag_clone(clone.lineage, target_name)
                # Reset fitness to 0 so the clone must prove itself in the new market
                clone.fitness_score = 0.0
                
            clones_to_move[target_name] = clones

        # Phase 2: Insert clones into the target islands
        for target_name, incoming_clones in clones_to_move.items():
            target_island = islands_dict[target_name]
            
            # Sort target population by fitness (Ascending / Lowest first)
            target_island.population.sort(key=lambda x: x.fitness_score)
            
            # Overwrite the weakest (bottom of the list) with incoming elite clones
            for i, clone in enumerate(incoming_clones):
                target_island.population[i] = clone