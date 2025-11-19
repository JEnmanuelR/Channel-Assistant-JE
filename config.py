import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Telegram Bot
    BOT_TOKEN = os.getenv("BOT_TOKEN", "8206208848:AAHdPiYMdcEBZHKnR6yyJzO4EU97df_B3Uo")
    GROUP_DB = int(os.getenv("GROUP_DB", -1003219087760))
    OWNER_ID = int(os.getenv("OWNER_ID", 6041621939))
    PROJECT_NAME = os.getenv("PROJECT_NAME", "MediaCenter ᴊ.ᴇ")
    OWNER_USERNAME = os.getenv("OWNER_USERNAME", "@JEnmanuelR")
    
    # Canales de promoción - ACTUALIZADOS
    channels_str = os.getenv("PROMOTION_CHANNELS", "-1002476599634,-1001727914420,-1001907052793,-1002235520425,-1002402528590,-1002846201814")
    PROMOTION_CHANNELS = [int(channel.strip()) for channel in channels_str.split(',')]
    
    # Donaciones
    DONATION_WALLETS = {
        'btc': {
            'address': os.getenv("BTC_ADDRESS", '1QArjA84e82JMzUfNwvzzZwRbgYCuR7VLk'),
            'min': 0.0001,
            'currency': 'BTC'
        },
        'eth': {
            'address': os.getenv("ETH_ADDRESS", '0xa979c6fec6bc62ba61ed00516601f9ff79af51db'),
            'min': 0.005,
            'currency': 'ETH (ERC20)'
        },
        'usdt_bep20': {
            'address': os.getenv("USDT_BEP20_ADDRESS", '0xa979c6fec6bc62ba61ed00516601f9ff79af51db'),
            'min': 1,
            'currency': 'USDT (BEP20)'
        },
        'usdt_trc20': {
            'address': os.getenv("USDT_TRC20_ADDRESS", 'TV82XjiTscSW2hyoQ5uiHftDpDmsiwyijZ'),
            'min': 5,
            'currency': 'USDT (TRC20)'
        },
        'usdt_erc20': {
            'address': os.getenv("USDT_ERC20_ADDRESS", '0xa979c6fec6bc62ba61ed00516601f9ff79af51db'),
            'min': 5,
            'currency': 'USDT (ERC20)'
        }
    }
    
    TELEGRAM_STARS_USERNAME = os.getenv("TELEGRAM_STARS_USERNAME", "JEnmanuelR")
    
    # Redis Cache
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    USE_REDIS = os.getenv("USE_REDIS", "false").lower() == "true"
    
    # API Configuration
    API_HOST = os.getenv("API_HOST", "0.0.0.0")
    API_PORT = int(os.getenv("API_PORT", 5000))
    
    # Web Panel
    WEB_HOST = os.getenv("WEB_HOST", "0.0.0.0")
    WEB_PORT = int(os.getenv("WEB_PORT", 8080))
    SECRET_KEY = os.getenv("SECRET_KEY", "tu-clave-secreta-aqui")