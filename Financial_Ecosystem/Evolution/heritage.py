class LineageTracker:
    @staticmethod
    def tag_clone(original_lineage: str, destination_island_name: str) -> str:
        """
        Appends a migration tag to a bot's lineage string.
        Example: "Bull_Native" becomes "Bull_Native->Bear"
        """
        # Prevent the string from getting absurdly long if it loops the ring multiple times
        if "->" in original_lineage and len(original_lineage.split("->")) > 3:
            return f"Multi_Mutt->{destination_island_name}"
            
        return f"{original_lineage}->{destination_island_name}"

    @staticmethod
    def combine_lineages(lineage1: str, lineage2: str) -> str:
        """
        Creates a hybrid tag when two bots from different origins breed.
        Example: "Bull_Native" + "Bear_Native" = "Hybrid(Bull_Native_x_Bear_Native)"
        """
        if lineage1 == lineage2:
            return lineage1
            
        # Logging is safely tucked away here so it ONLY triggers on true cross-pollination
        hybrid_tag = f"Hybrid({lineage1[:10]}_x_{lineage2[:10]})"
        print(f"[Lineage] New cross-breed detected: {hybrid_tag}")
        return hybrid_tag