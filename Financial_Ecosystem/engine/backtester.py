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
        Returns the final portfolio value (which serves as the Bot's fitness score).
        """
        if data_slice.empty:
            return self.initial_capital

        cash = self.initial_capital
        position_shares = 0
        
        # Chronological time-step loop
        for i in range(1, len(data_slice)):
            # Create a rolling window (e.g., last 250 days) so the bot can calculate moving averages
            # without slowing the engine down to O(N^2) time complexity.
            start_idx = max(0, i - window_size)
            market_window = data_slice.iloc[start_idx : i]
            
            latest_bar = market_window.iloc[-1]
            current_price = latest_bar['close']
            current_date = latest_bar['date']
            current_ticker = latest_bar['ticker']
            
            # 1. Get bot's decision
            signal = bot.generate_signal(market_window)
            
            # 2. Execution Logic
            if signal == "BUY" and position_shares == 0:
                # Calculate slippage (we buy slightly higher than the close price)
                execution_price = current_price * (1 + self.slippage)
                
                # Buy as many shares as possible
                position_shares = (cash - self.commission) // execution_price
                if position_shares > 0:
                    cash -= (position_shares * execution_price) + self.commission
                    
                    # LOG THE PURCHASE
                    if hasattr(bot, 'record_trade'):
                        bot.record_trade(
                            date=current_date,
                            action='BUY',
                            ticker=current_ticker,
                            price=execution_price,
                            shares=position_shares,
                            total_capital=cash + (position_shares * current_price)
                        )
                    
            elif signal == "SELL" and position_shares > 0:
                # Calculate slippage (we sell slightly lower than the close price)
                execution_price = current_price * (1 - self.slippage)
                
                # Liquidate position
                cash += (position_shares * execution_price) - self.commission
                
                # LOG THE SALE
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
                
        # Close out any open positions at the very end of the backtest window
        if position_shares > 0:
            final_bar = data_slice.iloc[-1]
            final_price = final_bar['close']
            cash += (position_shares * final_price) - self.commission
            
            # LOG THE LIQUIDATION
            if hasattr(bot, 'record_trade'):
                bot.record_trade(
                    date=final_bar['date'],
                    action='SELL (Closeout)',
                    ticker=final_bar['ticker'],
                    price=final_price,
                    shares=position_shares,
                    total_capital=cash
                )
            
        return cash