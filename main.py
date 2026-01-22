import os
from flask import Flask, request, abort, jsonify
from alpaca_trade_api import REST

app = Flask(__name__)

# Load keys from environment variables (set these in Render dashboard later)
API_KEY = os.environ.get('APCA_API_KEY')
API_SECRET = os.environ.get('APCA_API_SECRET')
BASE_URL = 'https://paper-api.alpaca.markets'  # Change to live URL when ready

api = REST(API_KEY, API_SECRET, BASE_URL)

# Security passphrase (set this in Render env vars too)
PASSPHRASE = os.environ.get('WEBHOOK_PASSPHRASE', 'change_this_to_something_secret')

# Current state tracking
state = {
    'trend': None,          # expects "bullish" or "bearish"
    'mean_reversion': None, # expects "buy", "sell", or None
    'confluence': None      # expects "buy", "sell", or None
}

@app.route('/webhook', methods=['POST'])
def webhook():
    if not request.is_json:
        abort(400)

    data = request.get_json()

    # Security check
    if data.get('passphrase') != PASSPHRASE:
        abort(403)

    indicator = data.get('indicator')
    signal = data.get('signal')
    symbol = data.get('symbol', 'SPY')  # fallback, or use {{ticker}} in TV alert

    # Update state if valid indicator
    if indicator in state:
        state[indicator] = signal if signal in ['bullish', 'bearish', 'buy', 'sell'] else None

    # Check for buy confluence
    if (state['trend'] == 'bullish' and
        state['mean_reversion'] == 'buy' and
        state['confluence'] == 'buy'):

        try:
            position = api.get_position(symbol)
            if position.side == 'short':  # close opposite first
                api.close_position(symbol)
        except:
            pass  # no position

        try:
            api.get_position(symbol)  # check if already long
        except:
            api.submit_order(
                symbol=symbol,
                qty=1,  # change to your size or calculate from account
                side='buy',
                type='market',
                time_in_force='gtc'
            )

    # Check for sell/short confluence (adjust if you don't short)
    elif (state['trend'] == 'bearish' and
          state['mean_reversion'] == 'sell' and
          state['confluence'] == 'sell'):

        try:
            position = api.get_position(symbol)
            if position.side == 'long':
                api.close_position(symbol)
        except:
            pass

        try:
            api.get_position(symbol)
        except:
            api.submit_order(
                symbol=symbol,
                qty=1,
                side='sell',
                type='market',
                time_in_force='gtc'
            )

    return jsonify({'status': 'received', 'state': state}), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
