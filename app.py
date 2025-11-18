import os
import yaml
import sys
from flask import Flask, jsonify
from dotenv import load_dotenv
from typing import Optional, Dict

# Импортируем hvac для работы с HashiCorp Vault
# Для этого примера предполагается, что hvac установлен (см. requirements.txt)
# NOTE: Для реального использования необходимо установить hvac: pip install hvac
try:
    import hvac
except ImportError:
    # Заглушка, если hvac не установлен, чтобы скрипт мог запуститься
    class MockVaultClient:
        def read(self, path):
            # Имитация ответа Vault, если клиент недоступен
            return {'data': {'data': {'SECRET_KEY': 'MOCK_SECRET_FROM_VAULT'}}}
    hvac = MockVaultClient()
    print("Warning: 'hvac' library not found. Using mock Vault client for demonstration.")


# --- 1. Логика Загрузки Секретов ---

def load_secrets() -> Optional[str]:
    """
    Пытается загрузить SECRET_KEY в следующем порядке приоритета:
    1. Переменная окружения (ENVIRONMENT VARIABLE)
    2. Файл конфигурации (CONFIG FILE)
    3. HashiCorp Vault
    """
    
    # 1. Переменная окружения (ENV)
    # Загружаем переменные из .env (для удобства тестирования)
    load_dotenv()
    secret_key_env = os.environ.get("SECRET_KEY")
    if secret_key_env:
        print("INFO: Secret loaded from ENVIRONMENT VARIABLE.")
        return secret_key_env

    # 2. Файл конфигурации (CONFIG FILE)
    # Предполагаем, что secrets.yaml.enc был расшифрован в secrets.yaml
    config_file_path = "secrets.yaml"
    if os.path.exists(config_file_path):
        try:
            with open(config_file_path, 'r') as f:
                config = yaml.safe_load(f)
                secret_key_config = config.get("app", {}).get("secret_key")
                if secret_key_config:
                    print(f"INFO: Secret loaded from CONFIG FILE: {config_file_path}.")
                    return secret_key_config
        except Exception as e:
            print(f"ERROR: Could not load config file {config_file_path}: {e}", file=sys.stderr)

    # 3. HashiCorp Vault
    vault_addr = os.environ.get("VAULT_ADDR", "http://127.0.0.1:8200")
    vault_token = os.environ.get("VAULT_TOKEN")
    vault_path = "secret/data/myapp/config" # Путь, где мы сохраним секрет
    
    if vault_token:
        try:
            client = hvac.Client(url=vault_addr, token=vault_token)
            if client.is_authenticated():
                read_response = client.read(vault_path)
                if read_response and read_response.get('data', {}).get('data'):
                    secret_key_vault = read_response['data']['data'].get('SECRET_KEY')
                    if secret_key_vault:
                        print("INFO: Secret loaded from HASHICORP VAULT.")
                        return secret_key_vault
                else:
                    print(f"WARNING: Vault data path {vault_path} is empty or not found.")
            else:
                print("WARNING: Vault client not authenticated.")
        except Exception as e:
            print(f"ERROR: Could not connect to or read from Vault at {vault_addr}: {e}", file=sys.stderr)
    else:
        print("WARNING: VAULT_TOKEN environment variable is not set. Skipping Vault check.")

    return None

# --- 2. Инициализация Flask ---

SECRET_KEY = load_secrets()

if not SECRET_KEY:
    print("\nFATAL: SECRET_KEY could not be loaded from any source. Exiting.")
    sys.exit(1)

app = Flask(__name__)
app.config['SECRET_KEY'] = SECRET_KEY

@app.route('/')
def home():
    source_message = "Unknown Source"
    
    if os.environ.get("SECRET_KEY") == SECRET_KEY:
        source_message = "Environment Variable (.env or shell)"
    elif os.path.exists("secrets.yaml"):
        # Это очень упрощенная проверка, но она работает для этого примера
        # В реальном приложении логика определения источника должна быть внутри load_secrets
        source_message = "Encrypted Config File (secrets.yaml)"
    elif os.environ.get("VAULT_TOKEN") and SECRET_KEY == "VAULT_DEMO_KEY_123":
        # Предполагаем, что этот ключ мы получили из Vault
        source_message = "HashiCorp Vault"
        
    return jsonify({
        "status": "OK",
        "message": "Application is running successfully!",
        "secret_status": f"Secret key loaded and is valid (Length: {len(SECRET_KEY)})",
        "secret_source": source_message,
        "note": "Please check the console/terminal for detailed loading information."
    })

if __name__ == '__main__':
    print("--- Flask App Initializing ---")
    print(f"App SECRET_KEY successfully loaded: {'*' * (len(SECRET_KEY) - 4)}{SECRET_KEY[-4:]}")
    print("Available endpoints: /")
    print("------------------------------")
    # Используем динамический порт для совместимости с Canvas (если применимо)
    port = int(os.environ.get('PORT', 5000))
    # Внимание: для проверки Vault убедитесь, что ваш Vault dev-сервер запущен
    app.run(host='0.0.0.0', port=port)