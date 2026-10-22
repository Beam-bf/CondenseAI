"""CondenseAI hourly water-balance, strategy comparison, and lifecycle economics.

Weather and demand series are a labelled synthetic demonstration profile because the
handoff archive contains no timestamped Dubai weather file. Units: water L/hour,
capacity L, costs AED (user-configurable assumptions), energy kWh.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any
import math
import numpy as np
import pandas as pd
from condensate_model import condensate

@dataclass
class Config:
    days: int = 90
    building_units: int = 10
    demand_scenario: str = "moderate"
    tank_min_l: int = 0
    tank_max_l: int = 5000
    tank_step_l: int = 500
    tank_l: int = 2000
    water_tariff_aed_m3: float = 8.0
    tank_cost_aed_per_l: float = 1.5
    pump_cost_aed: float = 1200.0
    piping_cost_aed: float = 1800.0
    pump_kw: float = 0.25
    electricity_tariff_aed_kwh: float = 0.35
    pump_head_m: float = 8.0
    pump_efficiency: float = 0.45
    treatment_aed_m3: float = 1.0
    maintenance_aed_year: float = 250.0
    project_years: int = 10
    discount_rate: float = 0.05
    forecast_error_pct: float = 20.0
    random_seed: int = 42
    max_release_l_h: float = 10000.0
    value_unmet_demand_aed_m3: float = 0.0


def validate(c: Config) -> None:
    if not 1 <= c.days <= 366: raise ValueError("days must be between 1 and 366")
    if not 1 <= c.building_units <= 10000: raise ValueError("building_units must be 1..10000")
    if c.tank_min_l < 0 or c.tank_max_l < c.tank_min_l or c.tank_step_l <= 0: raise ValueError("Invalid tank-size range")
    if c.tank_l < 0: raise ValueError("tank_l cannot be negative")
    for k in ["water_tariff_aed_m3","tank_cost_aed_per_l","pump_cost_aed","piping_cost_aed","pump_kw","electricity_tariff_aed_kwh","pump_head_m","treatment_aed_m3","maintenance_aed_year","discount_rate","forecast_error_pct"]:
        if getattr(c,k) < 0: raise ValueError(f"{k} cannot be negative")
    if not 0 < c.pump_efficiency <= 1: raise ValueError("pump_efficiency must be in (0,1]")
    if c.project_years < 1 or c.project_years > 50: raise ValueError("project_years must be 1..50")


def make_hourly_inputs(c: Config) -> pd.DataFrame:
    """Deterministic assumed Dubai-like seasonal/diurnal profile, NOT observed weather.
    Uses original psychrometric condensate function with explicit HVAC assumptions.
    """
    n=c.days*24; h=np.arange(n); day=h/24
    # Seasonal profile uses a warm demonstration period; diurnal cycle is synthetic.
    tout=34 + 5*np.sin(2*np.pi*(day/c.days)+0.4) + 3*np.sin(2*np.pi*(h%24/24-0.25))
    rhout=np.clip(0.48 + .17*np.sin(2*np.pi*(h%24/24+0.1)) - .08*np.sin(2*np.pi*day/c.days),.25,.85)
    tin=np.full(n,25.0); rhin=np.full(n,.55)
    f_out=.10; airflow=300.; tcoil=12.; contact=.80; run_share=.50; efficiency=.70; cap_kw=3.5
    condensate_lph=[]
    for t,r in zip(tout,rhout):
        res=condensate(float(t),float(r),25,.55,f_out,airflow,tcoil,contact,run_share,efficiency,cap_kw)
        condensate_lph.append(res['litres_day']/24*c.building_units)
    # Configurable assumed landscape demand profile, concentrated in early morning/evening.
    season=np.clip(.78 + .22*np.sin(2*np.pi*day/c.days + .8),.4,1.0)
    hour=h%24
    irrigation_window=np.where(((hour>=5)&(hour<9))|((hour>=17)&(hour<21)),1.0,0.08)
    base={"low":0.7,"moderate":1.8,"high":3.5}.get(c.demand_scenario)
    if base is None: raise ValueError("demand_scenario must be low, moderate, or high")
    demand=base*season*irrigation_window*c.building_units
    return pd.DataFrame({"hour":h,"day":(h//24)+1,"outdoor_temp_c":tout,"outdoor_rh_fraction":rhout,"condensate_l":condensate_lph,"demand_l":demand})


def simulate_tank(df: pd.DataFrame, capacity_l: float, strategy: str, c: Config) -> tuple[dict[str,Any],pd.DataFrame]:
    if strategy not in {"B_demand_following","C_forecast_aware"}: raise ValueError("Unknown recovery strategy")
    rng=np.random.default_rng(c.random_seed)
    pump_flow_limit = (c.pump_kw * 3.6e6 * c.pump_efficiency / (9.81 * c.pump_head_m)) if c.pump_head_m > 0 else c.max_release_l_h
    release_limit = min(c.max_release_l_h, pump_flow_limit)
    inflow=df.condensate_l.to_numpy(float); demand=df.demand_l.to_numpy(float)
    forecast=demand*np.maximum(0,1+rng.normal(0,c.forecast_error_pct/100,len(demand)))
    storage=0.; rows=[]; recovered=overflow=unmet=0.; pumping_kwh=0.; used=0.; total_in=float(inflow.sum())
    for i,(inc,dem) in enumerate(zip(inflow,demand)):
        start=storage
        # C only: reserve water when next-period forecast demand is higher than current demand;
        # release against current demand first if current demand exists. Forecast cannot see future actuals.
        available=start+inc
        overflow_i=max(0.,available-capacity_l)
        available=min(capacity_l,available)
        if strategy=="B_demand_following": release=min(available,dem,release_limit)
        else:
            next_forecast=forecast[i+1] if i+1<len(forecast) else forecast[i]
            reserve=min(capacity_l, max(0.,next_forecast*1.5))
            if dem>0: release=min(available,dem,release_limit)
            elif available>reserve: release=min(available-reserve,release_limit)
            else: release=0.
        storage=max(0.,available-release)
        unmet_i=max(0.,dem-release)
        # Pumping energy only for delivered volume: hydraulic energy / efficiency.
        pump_kwh=release*1000*9.81*c.pump_head_m/(3.6e6*c.pump_efficiency)/1000
        pumping_kwh+=pump_kwh; recovered+=inc-overflow_i; overflow+=overflow_i; unmet+=unmet_i; used+=release
        rows.append({"hour":int(df.hour.iloc[i]),"day":int(df.day.iloc[i]),"condensate_l":inc,"demand_l":dem,"storage_start_l":start,"release_l":release,"storage_end_l":storage,"overflow_l":overflow_i,"unmet_demand_l":unmet_i,"forecast_demand_l":forecast[i]})
    series=pd.DataFrame(rows)
    summary={"strategy":strategy,"condensate_generated_l":round(total_in,2),"water_recovered_l":round(max(0,total_in-overflow),2),"water_reused_l":round(used,2),"potable_displaced_l":round(used,2),"overflow_l":round(overflow,2),"unmet_demand_l":round(unmet,2),"tank_capacity_l":capacity_l,"mean_storage_l":round(float(series.storage_end_l.mean()),2),"max_storage_l":round(float(series.storage_end_l.max()),2),"tank_utilization_pct":round(100*float(series.storage_end_l.mean())/capacity_l,2) if capacity_l>0 else 0,"pumping_energy_kwh":round(pumping_kwh,4)}
    return summary,series


def economics(s: dict, c: Config, capacity_l: float) -> dict:
    water_m3=s['potable_displaced_l']/1000
    water_savings=water_m3*c.water_tariff_aed_m3
    pump_cost=s['pumping_energy_kwh']*c.electricity_tariff_aed_kwh
    treatment=water_m3*c.treatment_aed_m3
    annual_scale=365/(c.days*24) # hourly simulation period to annual-equivalent only if profile representative
    # Capital is tank + pump + piping; use cost once, not annualized into operating savings.
    capex=capacity_l*c.tank_cost_aed_per_l + (c.pump_cost_aed+c.piping_cost_aed if capacity_l>0 else 0)
    period_scale=365/c.days
    annual_water_savings=water_savings*period_scale
    annual_pump_cost=pump_cost*period_scale
    annual_treatment=treatment*period_scale
    annual_opex=annual_pump_cost+annual_treatment+(c.maintenance_aed_year if capacity_l>0 else 0)
    annual_net=annual_water_savings-annual_opex
    # Discounted NPV over configured years. The evaluation is an annualized extrapolation of a synthetic profile.
    annuity=sum(1/(1+c.discount_rate)**y for y in range(1,c.project_years+1))
    npv=annual_net*annuity-capex
    payback=capex/annual_net if annual_net>0 else None
    return {"capital_cost_aed":round(capex,2),"water_savings_aed_period":round(water_savings,2),"annualized_water_savings_aed":round(annual_water_savings,2),"pumping_cost_aed_period":round(pump_cost,2),"annualized_pumping_cost_aed":round(annual_pump_cost,2),"treatment_cost_aed_period":round(treatment,2),"annualized_treatment_cost_aed":round(annual_treatment,2),"annual_maintenance_aed":c.maintenance_aed_year if capacity_l>0 else 0,"annual_net_operating_benefit_aed":round(annual_net,2),"lifecycle_npv_aed":round(npv,2),"payback_years":round(payback,2) if payback is not None else None,"break_even_within_horizon":bool(npv>=0),"electricity_tariff_aed_kwh_assumption":c.electricity_tariff_aed_kwh}


def run_simulation(raw: dict) -> dict:
    c=Config(**{k:v for k,v in raw.items() if k in Config.__dataclass_fields__}); validate(c)
    df=make_hourly_inputs(c)
    # A: no recovery: all condensate discharged; irrigation is supplied by potable water.
    total_demand=float(df.demand_l.sum()); total_cond=float(df.condensate_l.sum())
    baseline={"strategy":"A_discharge_all","condensate_generated_l":round(total_cond,2),"water_recovered_l":0.,"water_reused_l":0.,"potable_displaced_l":0.,"overflow_l":0.,"unmet_demand_l":0.,"tank_capacity_l":0,"mean_storage_l":0,"max_storage_l":0,"tank_utilization_pct":0,"pumping_energy_kwh":0}
    baseline.update({"capital_cost_aed":0.,"water_savings_aed_period":0.,"annualized_water_savings_aed":0.,"annualized_pumping_cost_aed":0.,"annualized_treatment_cost_aed":0.,"annual_maintenance_aed":0,"annual_net_operating_benefit_aed":0.,"lifecycle_npv_aed":0.,"payback_years":None,"break_even_within_horizon":False})
    b,_=simulate_tank(df,c.tank_l,"B_demand_following",c)
    b.update(economics(b,c,c.tank_l))
    cc,_=simulate_tank(df,c.tank_l,"C_forecast_aware",c); cc.update(economics(cc,c,c.tank_l))
    candidates=[]
    sizes=list(range(c.tank_min_l,c.tank_max_l+1,c.tank_step_l))
    if c.tank_max_l not in sizes: sizes.append(c.tank_max_l)
    for size in sorted(set(sizes)):
        for strat in ["B_demand_following","C_forecast_aware"]:
            s,_=simulate_tank(df,size,strat,c); s.update(economics(s,c,size))
            # Objective is NPV minus an explicit unmet-demand penalty; default penalty is zero AED/m3.
            penalty=s['unmet_demand_l']/1000*c.value_unmet_demand_aed_m3*365/c.days*sum(1/(1+c.discount_rate)**y for y in range(1,c.project_years+1))
            s['objective_score_aed']=round(s['lifecycle_npv_aed']-penalty,2); candidates.append(s)
    best=max(candidates,key=lambda x:x['objective_score_aed'])
    _,series=simulate_tank(df,best['tank_capacity_l'],best['strategy'],c)
    # Use same input profile for both strategies; series is optimized candidate.
    chart=df.copy(); chart['storage_l']=series.storage_end_l; chart['release_l']=series.release_l; chart['overflow_l']=series.overflow_l; chart['unmet_demand_l']=series.unmet_demand_l
    # Strategy comparison uses the configured tank size; A baseline is no-recovery.
    comparison=[baseline,b,cc]
    return {"config":asdict(c),"data_status":{"weather":"synthetic deterministic Dubai-like profile; no timestamped weather file was included in handoff archive","condensate":"existing psychrometric condensate_model.py applied hourly with assumed HVAC parameters","demand":"assumed low/moderate/high landscape demand profile; not validated ET0","forecast":"simulated noisy demand forecast, seeded for reproducibility; not a real forecast model","costs":"user-configurable assumptions; electricity tariff default 0.35 AED/kWh is illustrative, not a verified UAE tariff"},"summary":{"period_days":c.days,"hours":len(df),"condensate_generated_l":round(total_cond,2),"irrigation_demand_l":round(total_demand,2),"recommended_tank_l":best['tank_capacity_l'],"recommended_strategy":best['strategy'],"recommended_npv_aed":best['lifecycle_npv_aed'],"recommendation_reason":"Highest lifecycle NPV among tested tank/strategy combinations under the configured assumptions. Forecast-aware strategy is not guaranteed to win."},"strategy_comparison":comparison,"tank_optimization":candidates,"recommended":best,"timeseries":chart.iloc[::max(1,len(chart)//500)].round(3).to_dict(orient='records'),"total_hours":len(df)}
