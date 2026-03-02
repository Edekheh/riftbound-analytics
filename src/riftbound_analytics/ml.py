from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session
from xgboost import XGBClassifier

from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import train_test_split

from .models import Match


@dataclass
class ModelResult:
    samples: int
    features: int
    accuracy: float
    roc_auc: float
    top_features: list[tuple[str, float]]


def _training_dataframe(session: Session, tournament_id: int | None = None) -> pd.DataFrame:
    stmt = select(Match).where(
        Match.champion1.is_not(None),
        Match.champion2.is_not(None),
        Match.winning_champion.is_not(None),
        Match.is_draw.is_(False),
        Match.is_bye.is_(False),
    )
    if tournament_id:
        stmt = stmt.where(Match.tournament_id == tournament_id)

    rows = []
    for match in session.execute(stmt).scalars().all():
        c1 = (match.champion1 or "").strip()
        c2 = (match.champion2 or "").strip()
        winner = (match.winning_champion or "").strip()
        if not c1 or not c2 or winner not in {c1, c2}:
            continue

        rows.append({"champion1": c1, "champion2": c2, "target": 1 if winner == c1 else 0})

    if not rows:
        return pd.DataFrame(columns=["champion1", "champion2", "target"])

    return pd.DataFrame(rows)


def train_matchup_xgboost(session: Session, tournament_id: int | None = None) -> ModelResult:
    df = _training_dataframe(session, tournament_id=tournament_id)
    if len(df) < 50:
        raise ValueError("Need at least 50 resolved matches with mapped champions to train XGBoost.")

    x = pd.get_dummies(df[["champion1", "champion2"]], prefix=["p1", "p2"], dtype=float)
    y = df["target"].astype(int)

    x_train, x_test, y_train, y_test = train_test_split(
        x,
        y,
        test_size=0.25,
        random_state=42,
        stratify=y,
    )

    model = XGBClassifier(
        n_estimators=240,
        max_depth=5,
        learning_rate=0.08,
        subsample=0.9,
        colsample_bytree=0.9,
        objective="binary:logistic",
        eval_metric="logloss",
        random_state=42,
    )
    model.fit(x_train, y_train)

    preds = model.predict(x_test)
    probs = model.predict_proba(x_test)[:, 1]

    acc = float(accuracy_score(y_test, preds))
    auc = float(roc_auc_score(y_test, probs))

    feature_importance = sorted(
        zip(x.columns.tolist(), model.feature_importances_.tolist()),
        key=lambda pair: pair[1],
        reverse=True,
    )

    return ModelResult(
        samples=len(df),
        features=x.shape[1],
        accuracy=acc,
        roc_auc=auc,
        top_features=feature_importance[:20],
    )
