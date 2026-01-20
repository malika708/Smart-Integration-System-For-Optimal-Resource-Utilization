# cost_predictor.py

import pandas as pd
import numpy as np
import pickle
from flask import Blueprint, request, render_template, jsonify
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import r2_score

cost_bp = Blueprint('cost_bp', __name__, url_prefix='/cost_predictor')

# Load and preprocess dataset
df = pd.read_csv("updated_prod_clean.csv")

columns_to_use = ["State", "District", "year"]
crop_price_columns = [col for col in df.columns if "harvest_price" in col]

df = df[columns_to_use + crop_price_columns].dropna()

label_encoders = {}
for col in ["State", "District"]:
    le = LabelEncoder()
    df[col] = le.fit_transform(df[col])
    label_encoders[col] = le

X = df[["State", "District", "year"]]
y = df[crop_price_columns]
model = RandomForestRegressor(n_estimators=100, random_state=42)
model.fit(X, y)

y_pred = model.predict(X)
r2_scores = {crop: r2_score(y[crop], y_pred[:, i]) for i, crop in enumerate(crop_price_columns)}

df["State"] = label_encoders["State"].inverse_transform(df["State"])
df["District"] = label_encoders["District"].inverse_transform(df["District"])

states = df["State"].unique()
districts = df["District"].unique()

@cost_bp.route('/', methods=['GET', 'POST'])
def cost_predictor():
    prediction = None
    accuracy = None

    if request.method == 'POST':
        state = request.form['state']
        district = request.form['district']
        year = int(request.form['year'])
        crop = request.form['crop']

        try:
            state_encoded = label_encoders["State"].transform([state])[0]
            district_encoded = label_encoders["District"].transform([district])[0]
        except ValueError:
            return render_template('cost_predictor.html', states=states, districts=[], crops=crop_price_columns,
                                   prediction="Invalid state or district selected.")

        input_data = np.array([[state_encoded, district_encoded, year]])
        predictions = model.predict(input_data)[0]
        predicted_price = predictions[crop_price_columns.index(crop)]

        formatted_crop = crop.replace('_harvest_price_(rs_per_quintal)', '').replace('_', ' ').title()
        accuracy = r2_scores.get(crop, 0) * 100

        prediction = f"Predicted price for {formatted_crop} in {district}, {state} for {year}: Rs {predicted_price:.2f} per quintal"

    return render_template('cost_predictor.html', states=states, districts=districts, crops=crop_price_columns,
                           prediction=prediction, accuracy=accuracy)


@cost_bp.route('/get_districts', methods=['POST'])
def get_districts():
    state = request.json.get('state')
    if state not in label_encoders["State"].classes_:
        return jsonify({"districts": []})

    valid_districts = df[df["State"] == state]["District"].unique()
    return jsonify({"districts": list(valid_districts)})
