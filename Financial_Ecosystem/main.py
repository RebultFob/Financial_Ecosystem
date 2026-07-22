import os
import glob
import shutil
from pathlib import Path
import pandas as pd
import kagglehub
import tkinter as tk
from tkinter import scrolledtext
import threading

# Core Ecosystem Imports
from Data.loader import DataLoader
from Data.featurizer import MarketFeaturizer
from islands.bull import BullIsland
from islands.bear import BearIsland
from islands.turtle import TurtleIsland
from islands.scout import ScoutIsland
from islands.fox import FoxIsland
from engine.backtester import EventDrivenBacktester
from engine.validator import WalkForwardValidator
from manager.allocator import CapitalAllocator
from Evolution.migration import RingMigration
from engine.persistence import ChampionVault

def clear_old_champions(champions_dir="champions"):
    """
    Wipes out old champion files/directories to prevent stale, 
    Great Depression-era strategies from poisoning the new run.
    """
    path = Path(champions_dir)
    if path.exists() and path.is_dir():
        shutil.rmtree(path)
        print(f"[Cleanup] Deleted old champions vault at: {path.absolute()}")
    
    # Recreate a fresh, empty directory for the new run
    path.mkdir(parents=True, exist_ok=True)
    print(f"[Setup] Created fresh champions vault at: {path.absolute()}")

class EcosystemGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Quant Ecosystem - Master Control")
        self.root.geometry("800x600")
        
        # UI Setup
        self.start_btn = tk.Button(root, text="Initialize & Run Ecosystem", font=("Arial", 12, "bold"), command=self.start_simulation)
        self.start_btn.pack(pady=10)
        
        self.log_area = scrolledtext.ScrolledText(root, wrap=tk.WORD, font=("Consolas", 10))
        self.log_area.pack(expand=True, fill='both', padx=10, pady=10)
        
    def log(self, message):
        """Thread-safe logging to the GUI text area."""
        self.log_area.insert(tk.END, message + "\n")
        self.log_area.see(tk.END)
        self.root.update_idletasks()

    def load_kaggle_csv(self):
        """
        Automatically downloads the dataset via kagglehub, 
        locates the CSV file(s), and formats them for the DataLoader.
        """
        self.log("[Data] Downloading dataset from Kaggle via kagglehub...")
        
        # 1. Download dataset 
        path = kagglehub.dataset_download('guillemservera/sp500-nasdaq-spy-qqq-ohlcv-data')
        self.log(f"[Data] Path to dataset files: {path}")
        
        # 2. Find all CSV files inside the downloaded folder directory
        csv_files = glob.glob(os.path.join(path, "**/*.csv"), recursive=True)
        if not csv_files:
            raise FileNotFoundError(f"No CSV files found in directory: {path}")
            
        dfs = []
        for file in csv_files:
            self.log(f"[Data] Parsing file: {os.path.basename(file)}")
            df = pd.read_csv(file)
            
            # 1940 cut off, depression data disrupts modern model training
            df['date'] = pd.to_datetime(df['date'])
            df = df[df['date'] >= "1940-01-01"].reset_index(drop=True)
            
            # Standardize columns to lowercase
            df.columns = [col.lower() for col in df.columns]
            
            # If the dataset doesn't have an explicit ticker column, infer it from the filename
            if 'ticker' not in df.columns and 'symbol' not in df.columns:
                ticker_name = os.path.basename(file).split('.')[0].upper()
                df['ticker'] = ticker_name
            else:
                df = df.rename(columns={'symbol': 'ticker'})
                
            # Map alternative naming conventions
            rename_map = {
                'date': 'date',
                'datetime': 'date',
                'open': 'open',
                'high': 'high',
                'low': 'low',
                'close': 'close',
                'adj close': 'adj_close',
                'adj_close': 'adj_close',
                'volume': 'volume'
            }
            df = df.rename(columns=rename_map)
            
            # Fallback for adjusted close if missing
            if 'adj_close' not in df.columns:
                df['adj_close'] = df['close']
                
            required_cols = ['ticker', 'date', 'open', 'high', 'low', 'close', 'adj_close', 'volume']
            
            # Keep only available standard columns
            valid_cols = [c for c in required_cols if c in df.columns]
            dfs.append(df[valid_cols])
            
        master_df = pd.concat(dfs, ignore_index=True)
        master_df['date'] = pd.to_datetime(master_df['date'])
        master_df.sort_values(by=['date', 'ticker'], inplace=True)
        
        self.log(f"[Data] Successfully loaded {len(master_df):,} rows of historical data.")
        return master_df.reset_index(drop=True)

    def start_simulation(self):
        self.start_btn.config(state=tk.DISABLED)
        self.log_area.delete(1.0, tk.END)
        self.log("=== STARTING QUANTITATIVE ECOSYSTEM ===")
        # Run in a background thread to keep GUI responsive
        threading.Thread(target=self.run_ecosystem, daemon=True).start()

    def run_ecosystem(self):
        try:
            # 1. Data Prep
            raw_prices = self.load_kaggle_csv()
            raw_funds = pd.DataFrame() # empty for testing 

            loader = DataLoader(raw_prices, raw_funds)
            featurizer = MarketFeaturizer()
            
            self.log("[Data] Featurizing market indicators...")
            clean_prices = featurizer.add_technical_indicators(loader.price_df)
            master_df = featurizer.merge_point_in_time_fundamentals(clean_prices, loader.fundamental_df)
            master_df.dropna(inplace=True) # Drop early rows with NaN indicators

            # 2. Engine Initialization
            backtester = EventDrivenBacktester(initial_capital=100000)
            validator = WalkForwardValidator(backtester)
            allocator = CapitalAllocator(min_floor_pct=0.10)
            migration = RingMigration(migration_rate=0.10) # Top 1% migrate
            
            # 3. Island Spawning
            islands = {
                "Bull": BullIsland(population_size=50),
                "Bear": BearIsland(population_size=50),
                "Turtle": TurtleIsland(population_size=50),
                "Scout": ScoutIsland(population_size=50),
                "Fox": FoxIsland(population_size=50)
            }
            self.log("[System] 5 Islands spawned with 50 bots each.")

            # Initialize the vault
            vault = ChampionVault(save_dir="champions/")
            # 3. Island Spawning
            islands = {
                "Bull": BullIsland(population_size=50),
                "Bear": BearIsland(population_size=50),
                # ... other islands
            }
            # 3. Island Spawning
            islands = {
                "Bull": BullIsland(population_size=50),
                "Bear": BearIsland(population_size=50),
                "Turtle": TurtleIsland(population_size=50),
                "Scout": ScoutIsland(population_size=50),
                "Fox": FoxIsland(population_size=50)
            }
            self.log("[System] 5 Islands spawned with 50 bots each.")

            # Initialize the vault
            vault = ChampionVault(save_dir="champions/")
            
            # --- CHAMPION INJECTION LOOP ---
            for name, island in islands.items():
                saved_genome = vault.load_best_genome(name)
                if saved_genome:
                    island.inject_champion_genome(saved_genome, injection_rate=0.20)
                    self.log(f"  [Vault] Injected 20% prior champion genomes into {name} Island Gen 0.")
            
            # --- NEW: CHAMPION INJECTION ---
            # If you have a known good genome from a previous run, inject it here
            known_bull_genome = vault.load_best_genome("Bull") # (Assuming you add a load method to your vault)
            if known_bull_genome:
                islands["Bull"].inject_champion_genome(known_bull_genome, injection_rate=0.20)
                self.log("[System] Injected Vault Champion into Bull Island Generation 0.")

            # 4. Walk-Forward Loop
            windows = validator.generate_rolling_windows(master_df, train_years=2, test_years=1)
            
            for i, window in enumerate(windows):
                self.log(f"\n--- Walk-Forward Window {i+1}/{len(windows)} ---")
                self.log(f"Training: {window['train_period']} | Testing: {window['test_period']}")
                
                island_results = {}
                
                # Train and Evaluate each island
                for name, island in islands.items():
                    self.log(f"  Evolving {name} Island...")
                    
                    champion, final_capital = validator.evaluate_island(
                        island, window['train'], window['test'], generations=5
                    )
                    
                    island_results[name] = final_capital

                    champion = island.get_champion()
                    
                    # STRICT $100k BASELINE: Every bot must prove it can grow $100k
                    baseline_capital = 100000.0 
                    final_capital_val = champion.fitness_score if champion else baseline_capital
                    
                    roi = ((final_capital_val / baseline_capital) - 1) * 100

                    # STRICT PROFITABILITY CHECK
                    if final_capital_val > baseline_capital:
                        saved_path = vault.save_champion(name, champion, window['train_period'])
                        self.log(f"-> Saved profitable {name} champion to: {saved_path} (ROI: {roi:+.2f}%)")
                        self.log(champion.display_rules()) 
                        
                        # DAILY TRADE OUTPUT: Show the system what it is actually doing
                        trade_df = champion.get_trade_history_df()
                        if not trade_df.empty:
                            os.makedirs("champions", exist_ok=True)
                            csv_path = f"champions/{name}_champion_trades.csv"
                            trade_df.to_csv(csv_path, index=False)
                            
                            self.log(f"\n    --- Recent Trade Activity ({name}) ---")
                            recent_trades = trade_df.tail(5) # Show the last 5 trades in the GUI
                            for _, row in recent_trades.iterrows():
                                # Format date nicely if it's a timestamp
                                date_str = str(row['date']).split(' ')[0] 
                                self.log(f"    {date_str} | {row['action']} {row['shares']} shares of {row['ticker']} @ ${row['price']:,.2f}")
                            self.log(f"    -> Exported all {len(trade_df)} trades to {csv_path}\n")
                    else:
                        self.log(f"-> Discarded {name} champion: Failed to beat $100k baseline (${final_capital_val:,.2f}, ROI: {roi:+.2f}%).")

                # CIO Allocation for the next period
                new_weights = allocator.allocate(island_results, initial_capital=100000)

                self.log("\n  [Manager] Target Portfolio Allocation for Next Window:")
                for bot_name, weight in new_weights.items():
                    self.log(f"    - {bot_name}: {weight * 100:.1f}%")
                
                # --- RING MIGRATION EVERY 5 WINDOWS ---
                if (i + 1) % 7 == 0:
                    self.log(f"\n  [Evolution] 7-Window Milestone Reached! Executing Ring Migration...")
                    migration.execute_migration(islands)
                else:
                    self.log(f"\n  [Evolution] Migration skipped (Window {i+1}/7). Islands continue local evolution.")
            
        except Exception as e:
            self.log(f"\n[ERROR] Simulation crashed: {str(e)}")
        finally:
            self.start_btn.config(state=tk.NORMAL)

if __name__ == "__main__":
    # Clear out old stale champions before launching GUI
    clear_old_champions("champions")
    
    root = tk.Tk()
    app = EcosystemGUI(root)
    root.mainloop()