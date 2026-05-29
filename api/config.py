from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    mqtt_host: str = "mosquitto"
    mqtt_port: int = 1883
    mqtt_topic_events: str = "frigate/events"
    mqtt_topic_stats: str = "frigate/stats"

    postgres_url: str = "postgresql://cctv:cctv_secret@postgres:5432/cctv_db"

    qdrant_host: str = "qdrant"
    qdrant_port: int = 6333
    qdrant_collection_faces: str = "faces"
    face_match_threshold: float = 0.5  # cosine similarity minimum untuk dianggap match

    frigate_api_url: str = "http://frigate:5000"

    ml_models_dir: str = "/app/ml_models"

    # Face recognition
    insightface_model: str = "buffalo_l"

    # ALPR
    alpr_confidence_threshold: float = 0.5
    ocr_confidence_threshold: float = 0.7

    class Config:
        env_file = ".env"


settings = Settings()
