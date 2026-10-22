from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Literal
from simulation import run_simulation

app=FastAPI(title="CondenseAI Simulation API", version="0.1.0", description="Engineering prototype; assumptions are returned with every result.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173","http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
class RunConfig(BaseModel):
    days:int=Field(90,ge=1,le=366); building_units:int=Field(10,ge=1,le=10000)
    demand_scenario:Literal['low','moderate','high']='moderate'
    tank_min_l:int=Field(0,ge=0); tank_max_l:int=Field(5000,ge=0); tank_step_l:int=Field(500,gt=0); tank_l:int=Field(2000,ge=0)
    water_tariff_aed_m3:float=Field(8,ge=0); tank_cost_aed_per_l:float=Field(1.5,ge=0); pump_cost_aed:float=Field(1200,ge=0); piping_cost_aed:float=Field(1800,ge=0)
    pump_kw:float=Field(.25,ge=0); electricity_tariff_aed_kwh:float=Field(.35,ge=0); pump_head_m:float=Field(8,ge=0); pump_efficiency:float=Field(.45,gt=0,le=1); treatment_aed_m3:float=Field(1,ge=0); maintenance_aed_year:float=Field(250,ge=0)
    project_years:int=Field(10,ge=1,le=50); discount_rate:float=Field(.05,ge=0,le=1); forecast_error_pct:float=Field(20,ge=0,le=200); random_seed:int=42; max_release_l_h:float=Field(10000,gt=0); value_unmet_demand_aed_m3:float=Field(0,ge=0)
@app.get('/api/health')
def health(): return {"status":"ok","service":"CondenseAI","mode":"prototype"}
@app.post('/api/simulate')
def simulate(config:RunConfig):
    try: return run_simulation(config.model_dump())
    except ValueError as e: raise HTTPException(status_code=422,detail=str(e))
