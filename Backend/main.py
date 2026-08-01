import json
import os
from datetime import datetime
from typing import List, Dict
from enum import Enum
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field
from fastapi.middleware.cors import CORSMiddleware


# --- 1. MODELLEK ---

class AttendanceStatus(str, Enum):
    PRESENT = "Jelen volt"
    MEGYE2 = "Megye 2-ben edzett"
    MAKEUP = "Pótolt"
    ABSENT = "Hiányzott"

class TrainingSession(BaseModel):
    date: datetime = Field(default_factory=datetime.now)
    status: AttendanceStatus = AttendanceStatus.PRESENT

class RunSession(BaseModel):
    date: datetime = Field(default_factory=datetime.now)
    distance_km: float = Field(gt=0)
    target_completed: bool = True

class PlayerCreate(BaseModel):
    name: str

class Player(BaseModel):
    id: int
    name: str
    trainings: List[TrainingSession] = Field(default_factory=list)
    runs: List[RunSession] = Field(default_factory=list)


# --- 2. FASTAPI ALKALMAZÁS & JSON MENTÉS ---

app = FastAPI(title="Player Tracker API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_FILE = "players.json"
db_players: Dict[int, Player] = {}
player_id_counter = 1

def save_data():
    data = {
        "player_id_counter": player_id_counter,
        "players": [player.model_dump(mode="json") for player in db_players.values()]
    }
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_data():
    global player_id_counter, db_players
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                player_id_counter = data.get("player_id_counter", 1)
                players_list = data.get("players", [])
                db_players = {p["id"]: Player(**p) for p in players_list}
        except Exception as e:
            print(f"Hiba az adatok betöltésekor: {e}")

load_data()


# --- 3. VÉGPONTOK ---

@app.get("/players", response_model=List[Player], tags=["Players"])
def get_all_players():
    return list(db_players.values())

@app.post("/players", response_model=Player, status_code=status.HTTP_201_CREATED, tags=["Players"])
def create_player(player_data: PlayerCreate):
    global player_id_counter
    
    new_player = Player(
        id=player_id_counter,
        name=player_data.name,
        trainings=[],
        runs=[]
    )
    
    db_players[player_id_counter] = new_player
    player_id_counter += 1
    
    save_data()
    return new_player

@app.delete("/players/{player_id}", status_code=status.HTTP_200_OK, tags=["Players"])
def delete_player(player_id: int):
    if player_id not in db_players:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Player not found"
        )
    
    deleted_player = db_players.pop(player_id)
    save_data()
    return {"message": f"Player '{deleted_player.name}' deleted"}


# POST: EDZÉS HOZZÁADÁSA / FELÜLÍRÁSA DÁTUM ALAPJÁN
@app.post("/players/{player_id}/trainings", response_model=Player, tags=["Sessions"])
def add_training_session(player_id: int, session: TrainingSession):
    if player_id not in db_players:
        raise HTTPException(status_code=404, detail="Player not found")
    
    player = db_players[player_id]
    new_date_str = session.date.strftime("%Y-%m-%d")
    
    # Ellenőrizzük, hogy létezik-e már edzés ezen a napon
    existing_index = None
    for idx, t in enumerate(player.trainings):
        if t.date.strftime("%Y-%m-%d") == new_date_str:
            existing_index = idx
            break
            
    if existing_index is not None:
        # Ha létezik, felülírjuk a meglévő rekordot
        player.trainings[existing_index] = session
    else:
        # Ha nem létezik, hozzáadjuk az új edzést
        player.trainings.append(session)
        
    save_data()
    return player


# POST: FUTÁS HOZZÁADÁSA / FELÜLÍRÁSA DÁTUM ALAPJÁN
@app.post("/players/{player_id}/runs", response_model=Player, tags=["Sessions"])
def add_run_session(player_id: int, session: RunSession):
    if player_id not in db_players:
        raise HTTPException(status_code=404, detail="Player not found")
    
    player = db_players[player_id]
    new_date_str = session.date.strftime("%Y-%m-%d")
    
    # Ellenőrizzük, hogy létezik-e már futás ezen a napon
    existing_index = None
    for idx, r in enumerate(player.runs):
        if r.date.strftime("%Y-%m-%d") == new_date_str:
            existing_index = idx
            break
            
    if existing_index is not None:
        # Ha létezik, felülírjuk a meglévő rekordot
        player.runs[existing_index] = session
    else:
        # Ha nem létezik, hozzáadjuk az új futást
        player.runs.append(session)
        
    save_data()
    return player