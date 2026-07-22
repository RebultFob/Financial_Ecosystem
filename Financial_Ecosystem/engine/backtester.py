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

        cash = self.initial_capital
        position_shares = 0
        buy_pr = 0.0
        
        # --- STAT TRACKERS ---
        completed_trades = 0
        winning_trades = 0
        gross_profit = 0.0
        gross_loss = 0.0
        
        peak_capital = self.initial_capital
        max_drawdown = 0.0
        
        # Chronological time-step loop
        for i in range(1, len(data_slice)):
            start_idx = max(0, i - window_size)
            market_window = data_slice.iloc[start_idx : i]
            
            latest_bar = market_window.iloc[-1]
            current_price = latest_bar['close']
            current_date = latest_bar['date']
            current_ticker = latest_bar['ticker']
            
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
            final_bar = data_slice.iloc[-1]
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
                    ticker=final_bar['ticker'],
                    price=execution_price,
                    shares=position_shares,
                    total_capital=cash
                )
            
            position_shares = 0

# --- 6. STAMP STATS & ADJUSTED FITNESS ONTO THE BOT OBJECT ---
        bot.completed_trades = completed_trades
        bot.win_rate = (winning_trades / completed_trades * 100.0) if completed_trades > 0 else 0.0
        
        if gross_loss > 0:
            bot.profit_factor = gross_profit / gross_loss
        else:
            bot.profit_factor = 99.9 if gross_profit > 0 else 0.0
            
        bot.max_drawdown = max_drawdown * 100.0

        # --- TRADE FREQUENCY FITNESS ADJUSTMENT ---
        # Define your target minimum trades for a 1-2 year window (e.g., at least 6 to 10 trades)
        target_min_trades = 6
        
        if completed_trades < target_min_trades:
            # Apply a penalty multiplier if it's under-trading (e.g., scales down the ROI gain)
            net_profit = cash - self.initial_capital
            penalty_factor = (completed_trades / target_min_trades)
            adjusted_cash = self.initial_capital + (net_profit * penalty_factor)
            bot.fitness_score = adjusted_cash
        else:
            # Fully reward the raw ending capital if trade frequency threshold is met
            bot.fitness_score = cash

        return bot.fitness_score