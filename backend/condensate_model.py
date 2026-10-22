"""CondenseAI physics model: litres of AC condensate per day.
Same equations as the simulation page. Pure Python, no dependencies."""
import math

P = 101.325  # air pressure, kPa


def sat_pressure(T):           # Eq 1: Magnus, max vapour pressure (kPa), T in deg C
    return 0.6112 * math.exp(17.62 * T / (243.12 + T))


def humidity_ratio(e):         # Eq 4: kg water per kg dry air, e in kPa
    return 0.621945 * e / (P - e)


def vapour_from_ratio(W):      # Eq 4 solved for e
    return W * P / (0.621945 + W)


def dew_point(e):              # Eq 1 solved for T (deg C)
    a = math.log(e / 0.6112)
    return 243.12 * a / (17.62 - a)


def condensate(T_out, RH_out, T_in, RH_in, f_out=0.10, airflow_m3h=300,
               T_coil=12.0, contact=0.80, run_share=0.50, efficiency=0.70,
               capacity_kw=3.5):
    """RH values and shares are fractions (0.55 = 55%). Returns a dict."""
    W_out = humidity_ratio(RH_out * sat_pressure(T_out))
    W_in = humidity_ratio(RH_in * sat_pressure(T_in))
    W_mix = f_out * W_out + (1 - f_out) * W_in           # mixing
    T_mix = f_out * T_out + (1 - f_out) * T_in
    e_mix = vapour_from_ratio(W_mix)
    T_dew = dew_point(e_mix)                              # does the coil condense?
    W_coil = humidity_ratio(sat_pressure(T_coil))
    cond = T_coil < T_dew
    dW = contact * (W_mix - W_coil) if cond else 0.0      # kg water per kg air
    TK = T_mix + 273.15
    rho = (P - e_mix) * 1000 / (287.05 * TK) + e_mix * 1000 / (461.5 * TK)
    m_air = rho * airflow_m3h / 3600                      # kg/s
    water = m_air * dW                                    # kg/s while running
    latent_kw = water * 2450
    cap_scale = min(1.0, capacity_kw / latent_kw) if latent_kw > 0 else 1.0
    litres_full = water * 86400 * cap_scale
    litres_day = litres_full * run_share * efficiency
    return dict(W_mix=W_mix, T_mix=T_mix, T_dew=T_dew, condensing=cond,
                dW=dW, m_air=m_air, latent_kw=latent_kw,
                capacity_limited=cap_scale < 1, litres_day=litres_day)


if __name__ == "__main__":
    r = condensate(35, 0.50, 24, 0.55)
    print("Central scenario:", round(r["litres_day"], 2), "L/day")
