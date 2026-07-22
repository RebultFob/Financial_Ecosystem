import os
import json
import pickle
from pathlib import Path
from datetime import datetime

class ChampionVault:
    def __init__(self, save_dir="champions/"):
        """
        Manages saving and loading of trained island champions to disk.
        """
        self.save_dir = Path(save_dir)
        self.save_dir.mkdir(parents=True, exist_ok=True)

    def save_champion(self, island_name: str, champion, train_period: str) -> str:
        """
        Serializes and saves a champion bot object and its genome to disk.
        Saves both JSON (for genome loading) and PKL (for full object restoration).
        """
        clean_period = train_period.replace(" ", "_")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        base_filename = f"{island_name}_champ_{clean_period}_{timestamp}"
        pkl_filepath = self.save_dir / f"{base_filename}.pkl"
        json_filepath = self.save_dir / f"{base_filename}.json"
        
        # Stamp metadata onto the champion object before saving
        champion.saved_timestamp = timestamp
        champion.training_window = train_period
        
        # 1. Save full pickle object
        with open(pkl_filepath, 'wb') as f:
            pickle.dump(champion, f)
            
        # 2. Save JSON genome & metadata for human reading & genome injection
        json_data = {
            'island': island_name,
            'train_period': train_period,
            'saved_timestamp': timestamp,
            'fitness_score': getattr(champion, 'fitness_score', 0.0),
            'lineage': getattr(champion, 'lineage', 'Unknown'),
            'genome': getattr(champion, 'genome', {})
        }
        with open(json_filepath, 'w') as f:
            json.dump(json_data, f, indent=4)
            
        return str(pkl_filepath)

    def load_best_genome(self, island_name: str) -> dict:
        """
        Searches for the latest saved champion file (JSON or PKL) for a specific island
        and returns its genome dictionary.
        """
        if not self.save_dir.exists():
            return None
            
        # 1. Primary Search: Look for JSON genome files
        json_files = sorted(self.save_dir.glob(f"{island_name}_*.json"), reverse=True)
        if json_files:
            latest_file = json_files[0]
            try:
                with open(latest_file, 'r') as f:
                    data = json.load(f)
                    return data.get('genome', data)
            except Exception as e:
                print(f"[Vault] Failed to load JSON genome from {latest_file}: {e}")

        # 2. Fallback Search: Look for PKL pickle files if no JSON exists
        pkl_files = sorted(self.save_dir.glob(f"{island_name}_*.pkl"), reverse=True)
        if pkl_files:
            latest_file = pkl_files[0]
            try:
                with open(latest_file, 'rb') as f:
                    bot = pickle.load(f)
                    return getattr(bot, 'genome', None)
            except Exception as e:
                print(f"[Vault] Failed to load PKL genome from {latest_file}: {e}")

        return None