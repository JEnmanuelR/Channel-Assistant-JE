import redis
import json
import pickle
from datetime import timedelta
from config import Config

class RedisCache:
    def __init__(self):
        self.redis_client = None
        self.use_redis = Config.USE_REDIS
        
        if self.use_redis:
            try:
                self.redis_client = redis.from_url(Config.REDIS_URL, decode_responses=True)
                self.redis_client.ping()
                print("✅ Redis Cache conectado exitosamente")
            except Exception as e:
                print(f"❌ Error conectando a Redis: {e}")
                self.use_redis = False
    
    def get(self, key):
        if not self.use_redis or not self.redis_client:
            return None
        
        try:
            value = self.redis_client.get(key)
            if value:
                return pickle.loads(value.encode('latin1'))
            return None
        except Exception as e:
            print(f"❌ Error obteniendo de Redis: {e}")
            return None
    
    def set(self, key, value, ttl=300):
        if not self.use_redis or not self.redis_client:
            return False
        
        try:
            serialized_value = pickle.dumps(value).decode('latin1')
            self.redis_client.setex(key, timedelta(seconds=ttl), serialized_value)
            return True
        except Exception as e:
            print(f"❌ Error guardando en Redis: {e}")
            return False
    
    def delete(self, key):
        if not self.use_redis or not self.redis_client:
            return False
        
        try:
            self.redis_client.delete(key)
            return True
        except Exception as e:
            print(f"❌ Error eliminando de Redis: {e}")
            return False
    
    def clear_pattern(self, pattern):
        if not self.use_redis or not self.redis_client:
            return False
        
        try:
            keys = self.redis_client.keys(pattern)
            if keys:
                self.redis_client.delete(*keys)
            return True
        except Exception as e:
            print(f"❌ Error limpiando patrón en Redis: {e}")
            return False
    
    def clear_all(self):
        if not self.use_redis or not self.redis_client:
            return False
        
        try:
            self.redis_client.flushdb()
            return True
        except Exception as e:
            print(f"❌ Error limpiando Redis: {e}")
            return False

# Instancia global de cache
cache = RedisCache()