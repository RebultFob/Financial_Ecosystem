import os
import glob
import copy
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
from islands.apex import ApexIsland
from engine.backtester import EventDrivenBacktester
from engine.validator import WalkForwardValidator
from manager.allocator import CapitalAllocator
from Evolution.migration import RingMigration
from engine.persistence import ChampionVault
from islands.council import CouncilBot
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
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
        self.start_date_entry.insert(0, "1985-09-25")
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
        self.island_combo = ttk.Combobox(top_inj_frame, values=["Bull", "Bear", "Turtle", "Scout", "Fox", "Apex"], width=10, state="readonly")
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
       # --- ISLAND-SPECIFIC GENOME TEMPLATES ---
        self.templates = {
            "Bull": """{
    "fast_ma_period": 10,
    "slow_ma_period": 50,
    "rsi_oversold": 30.0,
    "rsi_overbought": 80.0,
    "rsi_period": 14,
    "breakout_window": 20,
    "volume_multiplier": 2.5,
    "atr_multiplier": 2.0,
    "evolved_take_profit": 0.15,
    "evolved_stop_loss": 0.05,
    "evolved_max_holding_bars": 30,
    "position_size_pct": 0.20
}""",
            "Bear": """{
    "fast_ma_period": 5,
    "slow_ma_period": 20,
    "rsi_oversold": 20.0,
    "rsi_overbought": 70.0,
    "rsi_period": 14,
    "breakout_window": 15,
    "volume_multiplier": 1.5,
    "atr_multiplier": 2.5,
    "evolved_take_profit": 0.10,
    "evolved_stop_loss": 0.04,
    "evolved_max_holding_bars": 15,
    "position_size_pct": 0.15
}""",
            "Turtle": """{
    "fast_ma_period": 20,
    "slow_ma_period": 100,
    "rsi_oversold": 40.0,
    "rsi_overbought": 85.0,
    "rsi_period": 14,
    "breakout_window": 40,
    "volume_multiplier": 3.0,
    "atr_multiplier": 1.5,
    "evolved_take_profit": 0.25,
    "evolved_stop_loss": 0.08,
    "evolved_max_holding_bars": 60,
    "position_size_pct": 0.10
}""",
            "Scout": """{
    "fast_ma_period": 30,
    "slow_ma_period": 150,
    "rsi_oversold": 25.0,
    "rsi_overbought": 75.0,
    "rsi_period": 14,
    "breakout_window": 50,
    "volume_multiplier": 1.8,
    "atr_multiplier": 1.8,
    "evolved_take_profit": 0.30,
    "evolved_stop_loss": 0.10,
    "evolved_max_holding_bars": 90,
    "position_size_pct": 0.25
}""",
            "Fox": """{
    "fast_ma_period": 15,
    "slow_ma_period": 40,
    "rsi_oversold": 35.0,
    "rsi_overbought": 75.0,
    "rsi_period": 14,
    "breakout_window": 25,
    "volume_multiplier": 4.0,
    "atr_multiplier": 2.2,
    "evolved_take_profit": 0.12,
    "evolved_stop_loss": 0.06,
    "evolved_max_holding_bars": 20,
    "position_size_pct": 0.15
}""",
            "Apex": """{
    "fast_ma_period": 14,
    "slow_ma_period": 50,
    "rsi_oversold": 30.0,
    "rsi_overbought": 70.0,
    "rsi_period": 14,
    "breakout_window": 20,
    "volume_multiplier": 2.0,
    "atr_multiplier": 1.5,
    "evolved_take_profit": 0.15,
    "evolved_stop_loss": 0.05,
    "evolved_max_holding_bars": 40,
    "position_size_pct": 0.20,
    "conviction_threshold": 3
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
            
        # Safely parse or default GUI dates
        safe_start = start_date.strip() if start_date else "1985-09-25"
        safe_end = end_date.strip() if end_date else "2024-12-31"
        
        try:
            start_dt = pd.to_datetime(safe_start)
        except Exception:
            start_dt = pd.to_datetime("1985-09-25")
            
        try:
            end_dt = pd.to_datetime(safe_end)
        except Exception:
            end_dt = pd.to_datetime("2024-12-31")
            
        dfs = []
        for file in csv_files:
            df = pd.read_csv(file)
            
            date_col = None
            for col in df.columns:
                if col.lower() in ['date', 'datetime', 'time', 'timestamp']:
                    date_col = col
                    break
            if not date_col:
                date_col = df.columns[0]
                
            df[date_col] = pd.to_datetime(df[date_col], errors='coerce')
            df = df.dropna(subset=[date_col])
            
            filtered_df = df[(df[date_col] >= start_dt) & (df[date_col] <= end_dt)]
            if not filtered_df.empty:
                df = filtered_df
                
            df.columns = [col.lower() for col in df.columns]
            
            if 'ticker' not in df.columns and 'symbol' not in df.columns:
                df['ticker'] = os.path.basename(file).split('.')[0].upper()
            else:
                df = df.rename(columns={'symbol': 'ticker'})
                
            rename_map = {'datetime': 'date', 'adj close': 'adj_close', 'time': 'date', 'timestamp': 'date'}
            df = df.rename(columns=rename_map)
            if 'adj_close' not in df.columns:
                df['adj_close'] = df['close'] if 'close' in df.columns else df[df.columns[3]]
                
            required_cols = ['ticker', 'date', 'open', 'high', 'low', 'close', 'adj_close', 'volume']
            valid_cols = [c for c in required_cols if c in df.columns]
            dfs.append(df[valid_cols])
            
        master_df = pd.concat(dfs, ignore_index=True)
        master_df['date'] = pd.to_datetime(master_df['date'])
        master_df.sort_values(by=['date', 'ticker'], inplace=True)
        
        self.log(f"[Data] Loaded {len(master_df):,} rows spanning {master_df['date'].min().strftime('%Y-%m-%d')} to {master_df['date'].max().strftime('%Y-%m-%d')}.")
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
            
            # Safely merge fundamentals only if they exist
            if not raw_funds.empty:
                master_df = featurizer.merge_point_in_time_fundamentals(clean_prices, loader.fundamental_df)
            else:
                master_df = clean_prices
            
            # Safely drop only missing essential price/volume data instead of wiping the whole dataset
            essential_cols = [c for c in ['open', 'high', 'low', 'close', 'volume'] if c in master_df.columns]
            master_df.dropna(subset=essential_cols, inplace=True)
            
            # Forward-fill and back-fill remaining indicator warm-up NaNs
            master_df = master_df.bfill().ffill()

            # 2. Engine Initialization
            backtester = EventDrivenBacktester(initial_capital=100000)
            validator = WalkForwardValidator(backtester)
            allocator = CapitalAllocator(min_floor_pct=0.10)
            migration = RingMigration(migration_rate=0.10) 
            vault = ChampionVault(save_dir="champions/")

            # 3. Island Spawning
            islands = {
                "Bull": BullIsland(population_size=250),
                "Bear": BearIsland(population_size=250),
                "Turtle": TurtleIsland(population_size=250),
                "Scout": ScoutIsland(population_size=250),
                "Fox": FoxIsland(population_size=250),
                "Apex": ApexIsland(population_size=250)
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

# 4. High-Frequency Walk-Forward Setup (1-Month Rolling Blocks)
            windows = validator.generate_rolling_windows(
                master_df, 
                train_months=1,  
                test_months=1    
            )
            
            if not windows or len(windows) < 2:
                raise ValueError(
                    f"Walk-Forward Validator generated insufficient windows ({len(windows)} found). "
                    "This usually happens if master_df.dropna() wiped out too much data or your date range is too narrow."
                )
            # Hold out the very final window for the Apex vs. Council showdown
            showdown_window = windows.pop(-1) 
            
            all_time_champs = {}
            best_rois = {name: -999.0 for name in islands.keys()}
            
            for i, window in enumerate(windows):
                # --- EXPLICIT DATA SLICE DEFINITION ---
                train_df = window['train']
                test_df = window['test']
                
                self.log(f"\n--- Walk-Forward Window {i+1}/{len(windows)} ---")
                self.log(f"Training (Month): {window['train_period']} | Testing (Month): {window['test_period']}")
                
                island_results = {}
                for name, island in islands.items():
                    self.log(f"  Evolving {name} Island...")
                    
                    # Pass the explicit train_df and test_df into the evaluator
                    _, final_capital = validator.evaluate_island(
                        island, train_df, test_df, generations=4
                    )
                    
                    island_results[name] = final_capital
                    champion = island.get_champion()
                    
                    if champion:
                        champion.trade_history = []
                        backtester.run_backtest(champion, test_df)
                        champion.calculate_metrics()
                        
                        # Print daily trade execution log
                        if hasattr(champion, 'trade_history') and champion.trade_history:
                            self.log(f"    -> [{name} Champion] Executed {len(champion.trade_history)} trades:")
                        for t in champion.trade_history:
                            entry = t.get('entry_price', 0.0)
                            exit_p = t.get('exit_price', 0.0)
                            pnl = t.get('pnl', 0.0)
                            pnl_pct = t.get('pnl_pct', 0.0) * 100
                            self.log(f"       • Entry: ${entry:,.2f} | Exit: ${exit_p:,.2f} | PnL: ${pnl:,.2f} ({pnl_pct:+.2f}%)")
                    else:
                        self.log(f"    -> [{name} Champion] No trades executed in this window.")
                
                    baseline_capital = 100000.0 
                    final_capital_val = champion.fitness_score if champion else baseline_capital
                    roi = ((final_capital_val / baseline_capital) - 1) * 100

                   # --- 5% ROI HURDLE & STRICT CAP (MAX 2 CHAMPIONS PER ISLAND) ---
                    min_vault_roi_pct = 5.0
                    max_allowed_champions = 2  # Strict ceiling of 2 bots per island

                    if roi >= min_vault_roi_pct:
                        if roi > best_rois[name]:
                            best_rois[name] = roi
                            all_time_champs[name] = copy.deepcopy(champion)
                            
                            # --- 1. LENS THE FOLDER FOR EXISTING FILES ---
                            pattern = os.path.join("champions", f"{name}_*.pkl")
                            existing_files = sorted(glob.glob(pattern), key=os.path.getmtime)
                            
                            # --- 2. PRUNE OLDEST IF COUNT REACHES OR EXCEEDS 2 ---
                            while len(existing_files) >= max_allowed_champions:
                                oldest_file = existing_files.pop(0)  # Grabs the oldest by timestamp
                                try:
                                    os.remove(oldest_file)
                                    self.log(f"      [Vault Prune] Limit ({max_allowed_champions}) reached. Purged oldest file: {os.path.basename(oldest_file)}")
                                except Exception as e:
                                    self.log(f"      [Warning] Could not delete old file {oldest_file}: {e}")
                            
                            # --- 3. SAVE THE NEW CHAMPION USING STRICT GENERATION INDEX (i + 1) ---
                            # Passing 'i + 1' forces the naming structure to depend purely on the sequence, not a variable.
                            saved_path = vault.save_champion(name, champion, f"gen_{i + 1}")
                        
                            # --- 4. RE-INJECT TO ISLAND MEMORY ---
                            island.inject_champion_genome(champion.genome, injection_rate=0.10)
                            
                            self.log(f"👑 VAULT UPDATE: Saved new {name} champion to: {saved_path} (ROI: {roi:+.2f}%) | Active pool: {len(existing_files) + 1}/{max_allowed_champions}")
                        else:
                            self.log(f"-> {name} cleared the 5% threshold ({roi:+.2f}%), but did not exceed current vault record ({best_rois[name]:+.2f}%). Vault untouched.")
                    else:
                        self.log(f"-> Discarded {name} candidate: ROI {roi:+.2f}% is below the 5.0% vault requirement.")

                    # Track all-time best champions across windows
                    if roi > best_rois[name]:
                        best_rois[name] = roi
                        all_time_champs[name] = copy.deepcopy(champion)

                    if final_capital_val > baseline_capital:
                        saved_path = vault.save_champion(name, champion, window['train_period'])
                        self.log(f"-> Saved profitable {name} champion: {saved_path} (ROI: {roi:+.2f}%)")
                    else:
                        self.log(f"-> Discarded {name} candidate: Below baseline.")
                        
                new_weights = allocator.allocate(island_results, initial_capital=100000)
                
                if (i + 1) % migration_interval == 0:
                    migration.execute_migration(islands)

            # ==========================================
            # 5. HYPOTHESIS TEST: APEX VS. COUNCIL
            # ==========================================
            self.log("\n=== INITIATING HYPOTHESIS TEST: APEX VS. COUNCIL ===")
            self.log(f"Holdout Data (Unseen): {showdown_window['test_period']}")
            
            apex_champ = all_time_champs.pop("Apex", None)
            council_bot = CouncilBot(specialist_champions=all_time_champs, initial_capital=100000.0)
            
            self.log("Testing Apex Predator (Internalized Multi-Factor)...")
            apex_champ.reset_state()
            apex_final_capital = backtester.run_backtest(apex_champ, showdown_window['test'])
            apex_roi = ((apex_final_capital / 100000.0) - 1) * 100

            if hasattr(apex_champ, 'trade_history') and apex_champ.trade_history:
                self.log(f"  [Apex Trades: {len(apex_champ.trade_history)} total]")
                for t in apex_champ.trade_history:
                    self.log(f"    • {t.get('date', 'N/A')} | {t.get('action', 'TRADE')} | Price: ${t.get('price', 0):,.2f} | Volume: {t.get('shares', t.get('volume', 0)):,.2f}")
            
            self.log("Testing The Council (External Democratic Vote)...")
            council_final_capital = backtester.run_backtest(council_bot, showdown_window['test'])
            council_roi = ((council_final_capital / 100000.0) - 1) * 100
            # Evaluate The Council (The External Committee)
            self.log("Testing The Council (External Democratic Vote)...")
            council_final_capital = backtester.run_backtest(council_bot, showdown_window['test'])
            council_roi = ((council_final_capital / 100000.0) - 1) * 100
            
            # Print Council Trades with Voting Breakdown
            if hasattr(council_bot, 'trade_history') and council_bot.trade_history:
                self.log(f"  [Council Trades: {len(council_bot.trade_history)} total]")
                for t in council_bot.trade_history:
                    date = t.get('date', 'N/A')
                    action = t.get('action', 'TRADE')
                    price = t.get('price', 0.0)
                    shares = t.get('shares', t.get('volume', 0.0))
                    voters = ", ".join(t.get('voters', []))
                    buy_votes = t.get('buy_votes', 0)
                    
                    self.log(f"    • {date} | {action} | Price: ${price:,.2f} | Volume: {shares:,.2f}")
                    self.log(f"      🏛️ Council Consensus ({buy_votes} Votes): Voted BUY -> [{voters}]")
            else:
                self.log("  [Council Trades] No trades executed during the showdown window.")
            
            if hasattr(council_bot, 'trade_history') and council_bot.trade_history:
                self.log(f"  [Council Trades: {len(council_bot.trade_history)} total]")
                for t in council_bot.trade_history:
                    self.log(f"    • {t.get('date', 'N/A')} | {t.get('action', 'TRADE')} | Price: ${t.get('price', 0):,.2f} | Volume: {t.get('shares', t.get('volume', 0)):,.2f}")

            self.log("\n=== HYPOTHESIS TEST RESULTS ===")
            self.log(f"Apex ROI (Internalized) : {apex_roi:+.2f}% (${apex_final_capital:,.2f})")
            self.log(f"Council ROI (Committee) : {council_roi:+.2f}% (${council_final_capital:,.2f})")
            
            if apex_final_capital >= council_final_capital:
                self.log("\n🎯 ASSUMPTION CONFIRMED: The Apex successfully acts as an internalized council.")
                self.log("-> Recommendation: Prune the Council architecture. The multi-factor model reigns supreme.")
                ultimate_executive = apex_champ
            else:
                self.log("\n⚠️ ASSUMPTION CHALLENGED: The external committee outperformed the internalized model.")
                self.log("-> Recommendation: Keep the Council; split-brain specialization still has an edge here.")
                ultimate_executive = council_bot
                
            # Save the winning architecture to disk
            vault.save_champion("Ultimate_Executive", ultimate_executive, showdown_window['test_period'])
            
            # TRIGGER GRAND FINALE UI (Must use self. prefix!)
            self.root.after(0, lambda: self.generate_grand_finale(new_weights, island_results))
            
        except Exception as e:
            self.log(f"\n[ERROR] Simulation crashed: {str(e)}")
        finally:
            self.start_btn.config(state=tk.NORMAL)
            self.stage_btn.config(state=tk.NORMAL)
    def generate_grand_finale(self, final_weights, island_results, initial_capital=100000):
        """Generates a pop-up window with a Tear Sheet summarizing the ecosystem's final state."""
        self.log("\n=== GENERATING GRAND FINALE ANALYTICS ===")
        
        finale_window = tk.Toplevel(self.root)
        finale_window.title("Ecosystem Grand Finale - Portfolio Tear Sheet")
        finale_window.geometry("1000x500")
        
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 5))
        fig.patch.set_facecolor('#f0f0f0')
        
        # --- Chart 1: Final Target Allocation (Pie Chart) ---
        labels = list(final_weights.keys())
        sizes = [weight * 100 for weight in final_weights.values()]
        colors = ['#2ca02c', '#d62728', '#1f77b4', '#ff7f0e', '#9467bd', '#8c564b']
        
        # Filter out 0% allocations for a cleaner chart
        filtered_labels = [l for l, s in zip(labels, sizes) if s > 0]
        filtered_sizes = [s for s in sizes if s > 0]
        
        ax1.pie(filtered_sizes, labels=filtered_labels, autopct='%1.1f%%', startangle=140, colors=colors)
        ax1.set_title("Final Ecosystem Capital Allocation", fontweight='bold')
        
        # --- Chart 2: Final Window ROI Comparison (Bar Chart) ---
        island_names = list(island_results.keys())
        rois = [((cap / initial_capital) - 1) * 100 for cap in island_results.values()]
        
        bars = ax2.bar(island_names, rois, color=['#2ca02c' if roi > 0 else '#d62728' for roi in rois]) # or simply rois
        ax2.axhline(0, color='black', linewidth=1)
        ax2.set_title("Final Walk-Forward Window ROI (%)", fontweight='bold')
        ax2.set_ylabel("Return on Investment (%)")
        
        # Add labels on top of bars
        for bar in bars:
            yval = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width()/2, yval + (1 if yval > 0 else -2), f"{yval:.1f}%", ha='center', va='bottom', fontsize=9)
            
        plt.tight_layout()
        
        # Embed in Tkinter
        canvas = FigureCanvasTkAgg(fig, master=finale_window)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        self.log("[UI] Grand Finale Tear Sheet displayed.")
if __name__ == "__main__":
    root = tk.Tk()
    app = EcosystemGUI(root)
    root.mainloop()