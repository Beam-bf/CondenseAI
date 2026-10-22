import sys, os
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','backend'))
import pandas as pd
import pytest
from simulation import Config, simulate_tank, economics, run_simulation, validate

@pytest.fixture
def config(): return Config(days=2,building_units=1,tank_l=10,project_years=5)

def test_mass_balance_and_capacity(config):
    df=pd.DataFrame({'hour':[0,1,2,3],'day':[1,1,1,1],'condensate_l':[8.,8.,0.,0.],'demand_l':[0.,0.,12.,3.]})
    s,series=simulate_tank(df,10,'B_demand_following',config)
    assert (series.storage_end_l >= -1e-9).all()
    assert (series.storage_end_l <= 10+1e-9).all()
    assert abs(s['condensate_generated_l'] - s['water_recovered_l'] - s['overflow_l']) < 1e-6
    assert abs(s['water_reused_l'] + s['unmet_demand_l'] - df.demand_l.sum()) < 1e-6

def test_empty_full_zero_cases(config):
    df=pd.DataFrame({'hour':[0,1,2],'day':[1,1,1],'condensate_l':[0.,20.,0.],'demand_l':[5.,0.,0.]})
    s,series=simulate_tank(df,5,'B_demand_following',config)
    assert series.storage_end_l.max() <= 5
    assert s['overflow_l'] == 15
    assert s['unmet_demand_l'] == 5

def test_zero_capacity(config):
    df=pd.DataFrame({'hour':[0],'day':[1],'condensate_l':[5.],'demand_l':[3.]})
    s,_=simulate_tank(df,0,'B_demand_following',config)
    assert s['water_reused_l']==0 and s['overflow_l']==5 and s['unmet_demand_l']==3

def test_economics_no_false_payback(config):
    s={'potable_displaced_l':0,'pumping_energy_kwh':0}
    e=economics(s,config,0)
    assert e['payback_years'] is None
    assert e['lifecycle_npv_aed']==0

def test_api_payload_and_optimization():
    r=run_simulation({'days':2,'building_units':1,'tank_min_l':0,'tank_max_l':100,'tank_step_l':50,'tank_l':50,'project_years':2})
    assert len(r['strategy_comparison'])==3
    assert r['summary']['recommended_tank_l'] in [0,50,100]
    assert r['data_status']['weather'].startswith('synthetic')

def test_invalid_config():
    with pytest.raises(ValueError): validate(Config(days=0))
