from flask import Blueprint, render_template, request
import pandas as pd
import joblib
import numpy as np
import os

crop_advisor_bp = Blueprint("crop_advisor", __name__, template_folder="templates")

base_path = os.path.dirname(os.path.abspath(__file__))
model_path = os.path.join(base_path, "RandomForest_model.pkl")
label_encoder_path = os.path.join(base_path, "label_encoder.pkl")
dataset_path = os.path.join(base_path, "engineered_dataset.csv")

model = joblib.load(model_path)
label_enc = joblib.load(label_encoder_path)
data = pd.read_csv(dataset_path)

states = data["state_name"].unique().tolist()
districts_by_state = {
    state: data[data["state_name"] == state]["dist_name"].unique().tolist()
    for state in states
}

def predict_best_crop(state, district):
    X = data[(data['state_name'] == state) & (data['dist_name'] == district)]
    if X.empty:
        return None

    X = X.drop(['dist_name', 'state_name', 'best_crop'], axis=1, errors='ignore')

    categorical_cols = X.select_dtypes(include=['object']).columns
    for col in categorical_cols:
        X[col] = X[col].astype(str)
        X[col] = X[col].apply(lambda x: x if x in label_enc.classes_ else "unknown")
        X[col] = label_enc.transform(X[col])

    model_features = model.feature_names_in_
    for col in model_features:
        if col not in X.columns:
            X[col] = 0
    X = X[model_features]

    X = X.fillna(X.mean())

    probabilities = model.predict_proba(X)
    top_3_crops = label_enc.inverse_transform(np.argsort(probabilities, axis=1)[0, -3:][::-1])

    return top_3_crops

@crop_advisor_bp.route("/crop_advisor", methods=["GET", "POST"])
def crop_advisor():
    selected_state = None
    selected_district = None
    recommended_crops = None

    if request.method == "POST":
        selected_state = request.form.get("state")
        selected_district = request.form.get("district")

        if selected_state and selected_district:
            recommended_crops = predict_best_crop(selected_state, selected_district)
            recommended_crops = recommended_crops.tolist() if recommended_crops is not None else []

    return render_template(
        "crop_advisor.html",
        states=states,
        districts_by_state=districts_by_state,
        selected_state=selected_state,
        selected_district=selected_district,
        recommended_crops=recommended_crops
    )
