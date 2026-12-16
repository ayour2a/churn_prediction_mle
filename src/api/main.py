"""FastAPI backend: run make start; run Streamlit separately with make ui."""
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from src.api.schemas import Customer, BatchRequest, Prediction
from src.inference_pipeline.predict import Predictor, BUNDLE_DIR

def create_app(bundle_dir=BUNDLE_DIR):
    @asynccontextmanager
    async def lifespan(app):
        # Load once at startup; a missing/broken bundle prevents a falsely healthy server.
        app.state.predictor = Predictor(bundle_dir)
        try:
            yield
        finally:
            app.state.predictor.model.close()
            del app.state.predictor

    app = FastAPI(title="Churn Prediction API", version="0.1.0", lifespan=lifespan)

    @app.get("/health")
    def health():
        return {"status": "ready", "model_version": app.state.predictor.metadata["model_version"]}

    @app.post("/predict", response_model=Prediction)
    def predict(customer: Customer):
        try:
            return app.state.predictor.predict([customer.model_dump()])[0]
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/batch", response_model=list[Prediction])
    def batch(request: BatchRequest):
        try:
            return app.state.predictor.predict([c.model_dump() for c in request.customers])
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    return app

app = create_app()
