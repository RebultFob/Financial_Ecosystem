import pandas as pd

class EventDrivenBacktester:
    def __init__(self, initial_capital=100000.0, commission_per_trade=1.00, slippage_pct=0.001):
        """
        A strict, chronological event-driven simulated broker.
        commission_per_trade: Fixed fee per execution.
        slippage_pct: Simulates losing a fraction of a percent to the bid-ask spread (0.1%).
        """
        self.initial_capital = initial_capital
        self.commission = commission_per_trade
        self.slippage = slippage_pct

    def run_backtest(self, bot, data_slice: pd.DataFrame, window_size=250) -> float:
        """
        Runs a bot through historical data, feeding it a rolling window to prevent look-ahead bias.
        Stamps trade statistics onto the bot object and returns final portfolio value.
        """
        if data_slice.empty:
            return self.initial_capital

        # Determine tickers to process independently to prevent cross-ticker data contamination
        if 'ticker' in data_slice.columns and data_slice['ticker'].nunique() > 1:
            ticker_list = data_slice['ticker'].unique()
        else:
            ticker_list = [None]

        # Aggregate metrics across all tickers evaluated in the market band
        total_completed_trades = 0
        total_winning_trades = 0
        total_gross_profit = 0.0
        total_gross_loss = 0.0
        final_aggregate_cash = 0.0
        max_drawdown_overall = 0.0

        capital_per_ticker = self.initial_capital / len(ticker_list)

        for current_ticker_val in ticker_list:
            if current_ticker_val is not None:
                ticker_df = data_slice[data_slice['ticker'] == current_ticker_val].sort_values('date').reset_index(drop=True)
            else:
                ticker_df = data_slice

            if len(ticker_df) <= 1:
                continue

            cash = capital_per_ticker
            position_shares = 0
            buy_pr = 0.0
            
            # --- STAT TRACKERS ---
            completed_trades = 0
            winning_trades = 0
            gross_profit = 0.0
            gross_loss = 0.0
            
            peak_capital = capital_per_ticker
            max_drawdown = 0.0
            
            # Chronological time-step loop
            for i in range(1, len(ticker_df)):
                start_idx = max(0, i - window_size)
                market_window = ticker_df.iloc[start_idx : i]
                
                latest_bar = market_window.iloc[-1]
                current_price = latest_bar['close']
                current_date = latest_bar['date']
                current_ticker = latest_bar['ticker'] if 'ticker' in latest_bar else current_ticker_val
                
                # 1. Update Portfolio Peak & Max Drawdown
                current_capital = cash + (position_shares * current_price)
                if current_capital > peak_capital:
                    peak_capital = current_capital
                
                if peak_capital > 0:
                    drawdown = (peak_capital - current_capital) / peak_capital
                    if drawdown > max_drawdown:
                        max_drawdown = drawdown
                
                # 2. Get bot decision
                signal = bot.generate_signal(market_window)
                
                # 3. BUY Execution Logic
                if signal == "BUY" and position_shares == 0:
                    execution_price = current_price * (1 + self.slippage)
                    position_shares = (cash - self.commission) // execution_price
                    
                    if position_shares > 0:
                        cash -= (position_shares * execution_price) + self.commission
                        buy_pr = execution_price  # Track entry price for PnL
                        
                        if hasattr(bot, 'record_trade'):
                            bot.record_trade(
                                date=current_date,
                                action='BUY',
                                ticker=current_ticker,
                                price=execution_price,
                                shares=position_shares,
                                total_capital=cash + (position_shares * current_price)
                            )
                        
                # 4. SELL Execution Logic
                elif signal == "SELL" and position_shares > 0:
                    execution_price = current_price * (1 - self.slippage)
                    revenue = (position_shares * execution_price) - self.commission
                    cash += revenue
                    
                    # Trade Performance Math
                    trade_pnl = revenue - ((position_shares * buy_pr) + self.commission)
                    completed_trades += 1
                    
                    if trade_pnl > 0:
                        winning_trades += 1
                        gross_profit += trade_pnl
                    else:
                        gross_loss += abs(trade_pnl)
                    
                    if hasattr(bot, 'record_trade'):
                        bot.record_trade(
                            date=current_date,
                            action='SELL',
                            ticker=current_ticker,
                            price=execution_price,
                            shares=position_shares,
                            total_capital=cash
                        )
                    
                    position_shares = 0
                    buy_pr = 0.0
                    
            # --- 5. END OF WINDOW FORCED LIQUIDATION ---
            if position_shares > 0:
                final_bar = ticker_df.iloc[-1]
                final_price = final_bar['close']
                execution_price = final_price * (1 - self.slippage)
                
                revenue = (position_shares * execution_price) - self.commission
                cash += revenue
                
                trade_pnl = revenue - ((position_shares * buy_pr) + self.commission)
                completed_trades += 1
                
                if trade_pnl > 0:
                    winning_trades += 1
                    gross_profit += trade_pnl
                else:
                    gross_loss += abs(trade_pnl)
                
                if hasattr(bot, 'record_trade'):
                    bot.record_trade(
                        date=final_bar['date'],
                        action='SELL (CLOSE_WINDOW)',
                        ticker=final_bar['ticker'] if 'ticker' in final_bar else current_ticker_val,
                        price=execution_price,
                        shares=position_shares,
                        total_capital=cash
                    )
                
                position_shares = 0

            total_completed_trades += completed_trades
            total_winning_trades += winning_trades
            total_gross_profit += gross_profit
            total_gross_loss += gross_loss
            final_aggregate_cash += cash
            if max_drawdown > max_drawdown_overall:
                max_drawdown_overall = max_drawdown

        # Map back to original variable names for downstream metrics processing
        completed_trades = total_completed_trades
        winning_trades = total_winning_trades
        gross_profit = total_gross_profit
        gross_loss = total_gross_loss
        cash = final_aggregate_cash
        max_drawdown = max_drawdown_overall

# --- 6. STAMP STATS & ADJUSTED FITNESS ONTO THE BOT OBJECT ---
        bot.completed_trades = completed_trades
        bot.win_rate = (winning_trades / completed_trades * 100.0) if completed_trades > 0 else 0.0
        
        if gross_loss > 0:
            bot.profit_factor = gross_profit / gross_loss
        else:
            bot.profit_factor = 99.9 if gross_profit > 0 else 0.0
            
        bot.max_drawdown = max_drawdown * 100.0

        # --- CALCULATE & EXPOSE ROI ---
        net_profit = cash - self.initial_capital
        actual_roi_pct = (net_profit / self.initial_capital) * 100.0
        
        # Stamping it onto the bot so it can be accessed by the validator and logs!
        bot.roi_pct = actual_roi_pct  

        # --- GRADUATED FITNESS SHAPING (THE GRADIENT) ---
        target_min_trades = 6
        min_required_roi_pct = 5.0  # The 5% goal
        
        # 1. Calculate trade frequency penalty (0.0 to 1.0)
        trade_multiplier = min(1.0, completed_trades / target_min_trades) if target_min_trades > 0 else 1.0

        if net_profit > 0:
            if actual_roi_pct < min_required_roi_pct:
                # POSITIVE, BUT UNDER TARGET: Apply a smooth scaling penalty
                # Example: If a bot hits 2.5% ROI (half of 5%), it gets to keep half of its fitness gain.
                # This creates a steady "ramp" that teaches the GA to keep climbing toward 5%.
                roi_gradient_multiplier = actual_roi_pct / min_required_roi_pct
                adjusted_profit = net_profit * trade_multiplier * roi_gradient_multiplier
                
                bot.fitness_score = self.initial_capital + adjusted_profit
            else:
                # MET OR EXCEEDED TARGET: Full reward (minus any trade frequency penalty)
                bot.fitness_score = self.initial_capital + (net_profit * trade_multiplier)
        else:
            # NEGATIVE RETURN OR BREAK-EVEN: Use raw cash to maintain the downward gradient
            # (A bot that loses $10 is mathematically better than a bot that loses $5000)
            bot.fitness_score = cash 

        return bot.fitness_score