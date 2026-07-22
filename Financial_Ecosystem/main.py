import os
import glob
import shutil
import json
import pickle
import ast
from pathlib import Path
import pandas as pd
import kagglehub
import tkinter as tk
from tkinter import scrolledtext, ttk, filedialog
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
    """Wipes out old champion files to prevent stale strategy leakage."""
    path = Path(champions_dir)
    if path.exists() and path.is_dir():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)

class EcosystemGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Quant Ecosystem - Master Control Panel")
        self.root.geometry("850x850")
        
        # Store user-staged genetics before the run starts
        self.staged_injections = {}
        
        # --- 1. SIMULATION PARAMETERS FRAME ---
        control_frame = tk.LabelFrame(root, text=" Simulation Parameters ", font=("Arial", 10, "bold"), padx=10, pady=10)
        control_frame.pack(fill="x", padx=10, pady=5)
        
        tk.Label(control_frame, text="Start Date:").grid(row=0, column=0, sticky="e", padx=5)
        self.start_date_entry = tk.Entry(control_frame, width=12)
        self.start_date_entry.insert(0, "1940-01-01")
        self.start_date_entry.grid(row=0, column=1, padx=5)

        tk.Label(control_frame, text="End Date:").grid(row=0, column=2, sticky="e", padx=5)
        self.end_date_entry = tk.Entry(control_frame, width=12)
        self.end_date_entry.insert(0, "2024-12-31")
        self.end_date_entry.grid(row=0, column=3, padx=5)

        tk.Label(control_frame, text="Migration Interval:").grid(row=0, column=4, sticky="e", padx=5)
        self.migration_entry = tk.Entry(control_frame, width=5)
        self.migration_entry.insert(0, "7")
        self.migration_entry.grid(row=0, column=5, padx=5)

        self.start_btn = tk.Button(control_frame, text="Initialize & Run", font=("Arial", 10, "bold"), bg="#2e7d32", fg="white", command=self.start_simulation)
        self.start_btn.grid(row=0, column=6, padx=15)
        
        # --- 2. GENETICS INJECTION FRAME ---
        injection_frame = tk.LabelFrame(root, text=" Manual Champion Injection (Staging) ", font=("Arial", 10, "bold"), padx=10, pady=10)
        injection_frame.pack(fill="x", padx=10, pady=5)
        
        top_inj_frame = tk.Frame(injection_frame)
        top_inj_frame.pack(fill="x")
        
        tk.Label(top_inj_frame, text="Target Island:").pack(side="left", padx=5)
        self.island_combo = ttk.Combobox(top_inj_frame, values=["Bull", "Bear", "Turtle", "Scout", "Fox"], width=10, state="readonly")
        self.island_combo.set("Bull")
        self.island_combo.pack(side="left", padx=5)
        
        self.load_file_btn = tk.Button(top_inj_frame, text="Load .pkl / .json", command=self.load_champion_file)
        self.load_file_btn.pack(side="left", padx=10)
        
        self.stage_btn = tk.Button(top_inj_frame, text="Stage Genome for Run", bg="#1976d2", fg="white", font=("Arial", 9, "bold"), command=self.stage_injection)
        self.stage_btn.pack(side="left", padx=10)

        self.staged_status_lbl = tk.Label(top_inj_frame, text="Staged: None", fg="#d32f2f", font=("Arial", 9, "italic"))
        self.staged_status_lbl.pack(side="left", padx=15)
        
        # Text box for manual genome entry or viewing loaded genome
        tk.Label(injection_frame, text="Genome Parameters (Edit the values below. Keep the formatting intact):").pack(anchor="w", padx=5, pady=(5,0))
        self.genome_text = scrolledtext.ScrolledText(injection_frame, wrap=tk.WORD, height=9, font=("Consolas", 10), bg="#1e1e1e", fg="#569cd6", insertbackground="white")
        self.genome_text.pack(fill="x", padx=5, pady=5)
        
        # --- ISLAND-SPECIFIC GENOME TEMPLATES ---
        self.templates = {
            "Bull": """{
    # --- Bull Island (Momentum / Oversold Reversals) ---
    "rsi_oversold": 30.0,      # RSI level to trigger a buy
    "macd_threshold": 0.0,     # MACD signal crossover requirement
    "stop_loss_pct": 0.05,     # Cut losses at 5%
    "take_profit_pct": 0.15    # Lock in gains at 15%
}""",
            "Bear": """{
    # --- Bear Island (Short / Overbought Reversals) ---
    "rsi_overbought": 70.0,    
    "stop_loss_pct": 0.05,
    "take_profit_pct": 0.10
}""",
            "Turtle": """{
    # --- Turtle Island (Trend Following / Breakouts) ---
    "breakout_window": 20,     # Days for high/low channel breakout
    "stop_loss_pct": 0.08,
    "take_profit_pct": 0.20
}""",
            "Scout": """{
    # --- Scout Island (Fundamental Value) ---
    "pe_max": 15.0,            # Maximum Price-to-Earnings ratio
    "pb_max": 1.5,             # Maximum Price-to-Book ratio
    "stop_loss_pct": 0.10,
    "take_profit_pct": 0.25
}""",
            "Fox": """{
    # --- Fox Island (Hybrid / Multi-Factor) ---
    "volatility_multiplier": 1.5,
    "stop_loss_pct": 0.06,
    "take_profit_pct": 0.12
}"""
        }

        # Bind the combobox so it changes the text when a new island is selected
        self.island_combo.bind("<<ComboboxSelected>>", self.update_template_view)
        
        # Load the default text for whatever is currently selected (Bull)
        self.update_template_view()

        # --- 3. LOGGING FRAME ---
        self.log_area = scrolledtext.ScrolledText(root, wrap=tk.WORD, font=("Consolas", 10))
        self.log_area.pack(expand=True, fill='both', padx=10, pady=10)

    def update_template_view(self, event=None):
        """Updates the text box with the correct genome template when a new island is selected."""
        island_name = self.island_combo.get()
        
        # Clear current text
        self.genome_text.delete(1.0, tk.END)
        
        # Insert the matched template, or a blank dictionary if missing
        template = self.templates.get(island_name, "{\n    # No template found\n}")
        self.genome_text.insert(tk.END, template)

    def log(self, message):
        """Thread-safe logging to the GUI text area."""
        self.log_area.insert(tk.END, message + "\n")
        self.log_area.see(tk.END)
        self.root.update_idletasks()

    def load_champion_file(self):
        """Opens a file dialog, extracts the genome from a PKL or JSON, and puts it in the text area."""
        filepath = filedialog.askopenfilename(filetypes=[("Champion Files", "*.pkl *.json"), ("All Files", "*.*")])
        if not filepath:
            return
            
        try:
            genome = None
            if filepath.endswith('.json'):
                with open(filepath, 'r') as f:
                    data = json.load(f)
                    genome = data.get('genome', data)
            elif filepath.endswith('.pkl'):
                with open(filepath, 'rb') as f:
                    bot = pickle.load(f)
                    genome = getattr(bot, 'genome', None)
            
            if genome is not None:
                self.genome_text.delete(1.0, tk.END)
                self.genome_text.insert(tk.END, json.dumps(genome, indent=4))
                self.log(f"[UI] Extracted genome from {os.path.basename(filepath)}. Ready to stage.")
            else:
                self.log(f"[ERROR] Could not locate 'genome' data inside {os.path.basename(filepath)}.")
        except Exception as e:
            self.log(f"[ERROR] Failed to read file: {e}")

    def stage_injection(self):
        """Parses the text box and saves the genome dictionary to be injected on run."""
        island_name = self.island_combo.get()
        genome_str = self.genome_text.get(1.0, tk.END).strip()
        
        if not genome_str:
            self.log("[UI] Cannot stage empty genome. Please load a file or type parameters.")
            return
            
        try:
            # Try parsing as JSON first, fallback to python literal eval (for single quotes)
            try:
                genome_dict = json.loads(genome_str)
            except json.JSONDecodeError:
                genome_dict = ast.literal_eval(genome_str)
                
            if not isinstance(genome_dict, dict):
                raise ValueError("Parsed genome is not a dictionary.")
                
            self.staged_injections[island_name] = genome_dict
            self.log(f"[UI] SUCCESSFULLY STAGED custom genome for {island_name} Island.")
            
            # Update UI Status Label
            staged_names = ", ".join(self.staged_injections.keys())
            self.staged_status_lbl.config(text=f"Staged: {staged_names}", fg="#388e3c")
            
        except Exception as e:
            self.log(f"[ERROR] Invalid genome format: {e}. Please ensure it is a valid JSON or Python dictionary.")

    def load_kaggle_csv(self, start_date, end_date):
        self.log(f"[Data] Downloading dataset from Kaggle...")
        path = kagglehub.dataset_download('guillemservera/sp500-nasdaq-spy-qqq-ohlcv-data')
        
        csv_files = glob.glob(os.path.join(path, "**/*.csv"), recursive=True)
        if not csv_files:
            raise FileNotFoundError(f"No CSV files found in directory: {path}")
            
        dfs = []
        for file in csv_files:
            df = pd.read_csv(file)
            df['date'] = pd.to_datetime(df['date'])
            df = df[(df['date'] >= start_date) & (df['date'] <= end_date)].reset_index(drop=True)
            df.columns = [col.lower() for col in df.columns]
            
            if 'ticker' not in df.columns and 'symbol' not in df.columns:
                df['ticker'] = os.path.basename(file).split('.')[0].upper()
            else:
                df = df.rename(columns={'symbol': 'ticker'})
                
            rename_map = {'datetime': 'date', 'adj close': 'adj_close'}
            df = df.rename(columns=rename_map)
            if 'adj_close' not in df.columns:
                df['adj_close'] = df['close']
                
            required_cols = ['ticker', 'date', 'open', 'high', 'low', 'close', 'adj_close', 'volume']
            valid_cols = [c for c in required_cols if c in df.columns]
            dfs.append(df[valid_cols])
            
        master_df = pd.concat(dfs, ignore_index=True)
        master_df['date'] = pd.to_datetime(master_df['date'])
        master_df.sort_values(by=['date', 'ticker'], inplace=True)
        
        self.log(f"[Data] Loaded {len(master_df):,} rows ({start_date} to {end_date}).")
        return master_df.reset_index(drop=True)

    def start_simulation(self):
        self.start_btn.config(state=tk.DISABLED)
        self.stage_btn.config(state=tk.DISABLED)
        self.log_area.delete(1.0, tk.END)
        self.log("=== STARTING QUANTITATIVE ECOSYSTEM ===")
        threading.Thread(target=self.run_ecosystem, daemon=True).start()

    def run_ecosystem(self):
        try:
            start_date = self.start_date_entry.get().strip()
            end_date = self.end_date_entry.get().strip()
            migration_interval = int(self.migration_entry.get().strip())

            # 1. Data Prep
            raw_prices = self.load_kaggle_csv(start_date, end_date)
            raw_funds = pd.DataFrame() 
            loader = DataLoader(raw_prices, raw_funds)
            featurizer = MarketFeaturizer()
            
            self.log("[Data] Featurizing market indicators...")
            clean_prices = featurizer.add_technical_indicators(loader.price_df)
            master_df = featurizer.merge_point_in_time_fundamentals(clean_prices, loader.fundamental_df)
            master_df.dropna(inplace=True) 

            # 2. Engine Initialization
            backtester = EventDrivenBacktester(initial_capital=100000)
            validator = WalkForwardValidator(backtester)
            allocator = CapitalAllocator(min_floor_pct=0.10)
            migration = RingMigration(migration_rate=0.10) 
            vault = ChampionVault(save_dir="champions/")

            # 3. Island Spawning
            islands = {
                "Bull": BullIsland(population_size=50),
                "Bear": BearIsland(population_size=50),
                "Turtle": TurtleIsland(population_size=50),
                "Scout": ScoutIsland(population_size=50),
                "Fox": FoxIsland(population_size=50)
            }
            self.log("[System] 5 Islands spawned with 50 bots each.")

            # INJECT CHAMPION CONTENDERS
            for name, island in islands.items():
                if name in self.staged_injections:
                    # Inject user-provided custom genome first
                    island.inject_champion_genome(self.staged_injections[name], injection_rate=0.20)
                    self.log(f"  [Vault] *** Injected USER-STAGED contender genome into {name} Island. ***")
                else:
                    # Fallback to the best saved run from the vault
                    saved_genome = vault.load_best_genome(name)
                    if saved_genome:
                        island.inject_champion_genome(saved_genome, injection_rate=0.20)
                        self.log(f"  [Vault] Injected Vault contender genome into {name} Island.")

            # 4. Walk-Forward Loop
            windows = validator.generate_rolling_windows(master_df, train_years=2, test_years=1)
            
            for i, window in enumerate(windows):
                self.log(f"\n--- Walk-Forward Window {i+1}/{len(windows)} ---")
                self.log(f"Training: {window['train_period']} | Testing: {window['test_period']}")
                
                island_results = {}
                for name, island in islands.items():
                    self.log(f"  Evolving {name} Island...")
                    
                    _, final_capital = validator.evaluate_island(
                        island, window['train'], window['test'], generations=5
                    )
                    
                    island_results[name] = final_capital
                    champion = island.get_champion()
                    
                    # --- RE-RUN BACKTEST ON CHAMPION TO POPULATE TRADE LEDGER ---
                    if champion:
                        champion.trade_log = []
                        backtester.run_backtest(champion, window['test'])
                        champion.calculate_metrics()
                    
                    baseline_capital = 100000.0 
                    final_capital_val = champion.fitness_score if champion else baseline_capital
                    roi = ((final_capital_val / baseline_capital) - 1) * 100

                    if final_capital_val > baseline_capital:
                        saved_path = vault.save_champion(name, champion, window['train_period'])
                        self.log(f"-> Saved profitable {name} champion: {saved_path} (ROI: {roi:+.2f}%)")
                        
                        # --- UI PERFORMANCE METRICS DISPLAY ---
                        trades = getattr(champion, 'completed_trades', 0)
                        win_rt = getattr(champion, 'win_rate', 0.0)
                        prof_fac = getattr(champion, 'profit_factor', 0.0)
                        max_dd = getattr(champion, 'max_drawdown', 0.0)
                        
                        self.log(f"    📊 Performance Metrics:")
                        self.log(f"       • Total Trades  : {trades}")
                        self.log(f"       • Win Rate      : {win_rt:.2f}%")
                        self.log(f"       • Profit Factor : {prof_fac:.2f}")
                        self.log(f"       • Max Drawdown  : {max_dd:.2f}%")
                        
                        # Attempt to print native bot rules if they exist
                        if hasattr(champion, 'display_rules'):
                            try:
                                native_rules = champion.display_rules()
                                if native_rules and isinstance(native_rules, str):
                                    self.log(native_rules)
                            except Exception:
                                pass
                        
                        trade_df = champion.get_trade_history_df()
                        if not trade_df.empty:
                            csv_path = f"champions/{name}_champion_trades.csv"
                            trade_df.to_csv(csv_path, index=False)
                            self.log(f"    -> Exported {len(trade_df)} trades to {csv_path}")
                    else:
                        self.log(f"-> Discarded {name} candidate: Below $100k baseline (${final_capital_val:,.2f}, ROI: {roi:+.2f}%).")
                new_weights = allocator.allocate(island_results, initial_capital=100000)
                self.log("\n  [Manager] Target Allocations:")
                for bot_name, weight in new_weights.items():
                    self.log(f"    - {bot_name}: {weight * 100:.1f}%")
                
                if (i + 1) % migration_interval == 0:
                    self.log(f"\n  [Evolution] Window {i+1}: Executing Ring Migration (Every {migration_interval} windows)...")
                    migration.execute_migration(islands)

        except Exception as e:
            self.log(f"\n[ERROR] Simulation crashed: {str(e)}")
        finally:
            self.start_btn.config(state=tk.NORMAL)
            self.stage_btn.config(state=tk.NORMAL)

if __name__ == "__main__":
    clear_old_champions("champions")
    root = tk.Tk()
    app = EcosystemGUI(root)
    root.mainloop()