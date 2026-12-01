from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

Binary = Literal["Yes", "No"]
Addon = Literal["Yes", "No", "No internet service"]

class Customer(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)
    customerID: str = Field(min_length=1)
    gender: Literal["Male", "Female"]
    SeniorCitizen: int = Field(ge=0, le=1, strict=True)
    Partner: Binary
    Dependents: Binary
    tenure: int = Field(ge=0, strict=True)
    PhoneService: Binary
    MultipleLines: Literal["Yes", "No", "No phone service"]
    InternetService: Literal["DSL", "Fiber optic", "No"]
    OnlineSecurity: Addon
    OnlineBackup: Addon
    DeviceProtection: Addon
    TechSupport: Addon
    StreamingTV: Addon
    StreamingMovies: Addon
    Contract: Literal["Month-to-month", "One year", "Two year"]
    PaperlessBilling: Binary
    PaymentMethod: Literal["Electronic check", "Mailed check", "Bank transfer (automatic)", "Credit card (automatic)"]
    MonthlyCharges: float = Field(ge=0)
    TotalCharges: float = Field(ge=0)

class BatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customers: list[Customer] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_ids(self):
        ids = [customer.customerID for customer in self.customers]
        if len(ids) != len(set(ids)):
            raise ValueError("Customer IDs must be unique within a batch.")
        return self

class RiskFactor(BaseModel):
    feature: str
    value: float
    shap_log_odds: float

class Prediction(BaseModel):
    customerID: str
    churn_probability: float
    prediction: int
    threshold: float
    model_version: str
    top_risk_factors: list[RiskFactor]
    explanation_base_log_odds: float
    explanation_score_log_odds: float
