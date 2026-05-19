Results {
    "id": "...",
    "timestamp": "...", // when did the timestamp happen
    "readings": {
        "ph": 7.4,
        "cod": 380,
        "bod": 210,
        "tss": 290,
        "temperature": 18.4,
        "toxicity": 0.12
    },
    "compliance": {...},
    "anomaly": {...},
    "predictions": [...],
    "risk_score": 64.2, // arbritrary risk score
    "alerts": [...] // what indicators are under alert.
}

Analysis{
    id: analysis_001
    reading_id: reading_001
    timestamp: 2026-05-18T14:30:00Z 
    compliance_status: WARNING //what is the compliance level?
    compliance_json: {...} // compliance level of each predicted score
    anomaly_score: 0.22 // how anomalous is this analysis
    is_anomaly: 0 // is the data anomalous
    risk_score: 63.5 // given that the predicaiton true, how risky will the situation be
    predictions_json: [...] // actual prediction score
    alert_level: WARNING // overlall alert level
    alerts_json: [...] // alert levels for each indicator
    created_at: 2026-05-18T14:30:01Z
}





