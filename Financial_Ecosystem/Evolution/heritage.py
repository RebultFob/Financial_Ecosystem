import re

class LineageTracker:
    @staticmethod
    def _extract_gen(lineage: str):
        """Extracts the base name and generation multiplier from a lineage string."""
        # Strip out migration history tags for the purpose of generation math
        base_part = lineage.split("->")[0] 
        
        # Look for the 'Nx' pattern at the end of the string
        match = re.search(r'(\d+)x$', base_part)
        if match:
            gen = int(match.group(1))
            name = base_part[:match.start()]
            return name, gen
            
        return base_part, 1

    @staticmethod
    def combine_lineages(lineage1: str, lineage2: str) -> str:
        """
        Creates a generational tag (e.g., Bear2x) or a hybrid tag when combining genes.
        """
        name1, gen1 = LineageTracker._extract_gen(lineage1)
        name2, gen2 = LineageTracker._extract_gen(lineage2)
        
        new_gen = max(gen1, gen2) + 1
        
        if name1 == name2:
            return f"{name1}{new_gen}x"
        else:
            # Shorten hybrid tags to keep them readable
            new_name = f"Hybrid({name1[:4]}-{name2[:4]})"
            print(f"[Lineage] New cross-breed detected: {new_name}{new_gen}x")
            return f"{new_name}{new_gen}x"

    @staticmethod
    def tag_clone(original_lineage: str, destination_island_name: str) -> str:
        """Appends a migration tag to a bot's lineage string."""
        if "->" in original_lineage and len(original_lineage.split("->")) > 3:
            return f"Multi_Mutt->{destination_island_name}"
            
        return f"{original_lineage}->{destination_island_name}"