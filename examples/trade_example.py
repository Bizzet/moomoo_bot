from moomoo import OpenQuoteContext, OpenSecTradeContext, TrdSide, TrdEnv, OrderType
from datetime import datetime
import os

# Create output directory if it doesn't exist
output_dir = "trade_outputs"
if not os.path.exists(output_dir):
    os.makedirs(output_dir)

# Create output file with timestamp
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
output_file = os.path.join(output_dir, f"trade_log_{timestamp}.txt")

# Stock code for SPY
stock_code = "US.SPY"
quantity = 1  # Number of shares

with open(output_file, 'w', encoding='utf-8') as f:
    f.write(f"Trade Log - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    f.write("=" * 50 + "\n\n")
    
    # Get market snapshot for SPY to retrieve current mark price
    quote_ctx = OpenQuoteContext(host='127.0.0.1', port=11111)  # Create quote object
    ret, data = quote_ctx.get_market_snapshot([stock_code])  # Get market snapshot for SPY
    
    if ret == 0:
        # Extract current mark price (using last_price as mark price)
        current_price = data['last_price'][0] if 'last_price' in data.columns else data['cur_price'][0]
        f.write(f"Market Snapshot ({stock_code}):\n")
        f.write(str(data) + "\n\n")
        f.write(f"Current Mark Price: ${current_price:.2f}\n\n")
        print(f"Current mark price of SPY: ${current_price:.2f}")
        print(f"Market snapshot saved to {output_file}")
    else:
        f.write(f"Failed to retrieve market snapshot: {data}\n")
        print(f"Failed to retrieve market snapshot: {data}")
        quote_ctx.close()
        exit()
    
    quote_ctx.close()  # Close object to prevent the number of connections from running out
    
    # Place limit order at current mark price
    trd_ctx = OpenSecTradeContext(host='127.0.0.1', port=11111)  # Create trade object
    ret, order_result = trd_ctx.place_order(
        price=current_price,
        qty=quantity,
        code=stock_code,
        trd_side=TrdSide.BUY,
        order_type=OrderType.NORMAL,  # Limit order
        trd_env=TrdEnv.SIMULATE  # Paper trading account (Change to TrdEnv.REAL for live trading)
    )
    
    if ret == 0:
        f.write(f"Limit Order Result:\n")
        f.write(f"Order Type: LIMIT\n")
        f.write(f"Stock: {stock_code}\n")
        f.write(f"Price: ${current_price:.2f}\n")
        f.write(f"Quantity: {quantity}\n")
        f.write(f"Side: BUY\n")
        f.write(f"Full Response: {str(order_result)}\n")
        print(f"Limit order placed successfully at ${current_price:.2f}")
    else:
        f.write(f"Failed to place order: {order_result}\n")
        print(f"Failed to place order: {order_result}")
    
    print(f"Order result saved to {output_file}")
    trd_ctx.close()  # Close object to prevent the number of connections from running out

print(f"\nAll output saved to: {output_file}")
