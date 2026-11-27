/*
 * ident.c - Identification du modèle thermique et auto-réglage des boucles.
 */
#include "ident.h"
#include "ecu_util.h"
#include <math.h>
#include <string.h>

#define SAMPLE_MIN_OK_S   3300u   /* secondes exploitables par heure       */
#define SAMPLE_MAX_BAD_S  300u
#define SAMPLE_Q_RATIO    0.9     /* part de l'heure avec débit mesuré     */
#define MODE_DEBIT_RATIO  0.8     /* part des heures avec débit -> mode    */
#define EM_DTM_MIN_K      2.0f    /* Tm - Ti mini exploitable              */
#define EM_STEADY_TM_K    2.0f    /* heure stabilisée : variation de Tm    */
#define EM_STEADY_DT_K    0.7f    /*                    variation de dT    */
#define EM_N_MIN          1.0f
#define EM_N_MAX          1.5f
#define EM_N_STEP         0.02f
#define EM_MIN_SAMPLES    24u
#define N_SHARP_R2        0.005f  /* gain de R2 mini pour retenir un n identifié */
#define CURVE_STEP_MAX_K  3.0f    /* correction max de courbe par jour     */

/* ======================================================================= */
/*  Collecte des moyennes horaires                                         */
/* ======================================================================= */

void ident_init(ident_circ_t *id)
{
    memset(id, 0, sizeof(*id));
    id->room_age_s = UINT32_MAX;
    id->flow_age_s = UINT32_MAX;
}

void ident_set_room(ident_circ_t *id, float t_room)
{
    id->room = t_room;
    id->room_age_s = 0u;
}

void ident_set_flow(ident_circ_t *id, float m3h)
{
    id->flow_m3h = m3h;
    id->flow_age_s = 0u;
}

bool ident_flow_ok(const ident_circ_t *id)
{
    return id->flow_age_s <= IDENT_FLOW_MAX_AGE_S;
}

static void push_sample(ident_circ_t *id, const ident_sample_t *s)
{
    if (id->count >= IDENT_NB_SAMPLES) {
        memmove(&id->buf[0], &id->buf[1], (IDENT_NB_SAMPLES - 1u) * sizeof(id->buf[0]));
        id->buf[IDENT_NB_SAMPLES - 1u] = *s;
    } else {
        id->buf[id->count++] = *s;
    }
}

bool ident_collect(ident_circ_t *id, const ecu_time_t *now, bool usable,
                   float te, float tdep, float tret)
{
    uint32_t h = now->day_count * 24u + now->hour;
    bool closed = false;

    if (id->room_age_s < UINT32_MAX) {
        id->room_age_s++;
    }
    if (id->flow_age_s < UINT32_MAX) {
        id->flow_age_s++;
    }
    if (!id->started) {
        id->started = true;
        id->cur_hour = h;
    }
    if (h != id->cur_hour) {
        if (id->n_ok >= SAMPLE_MIN_OK_S && id->n_bad <= SAMPLE_MAX_BAD_S) {
            ident_sample_t s;
            s.hour = id->cur_hour;
            s.te = (float)(id->s_te / id->n_ok);
            s.tm = (float)(id->s_tm / id->n_ok);
            s.dt = (float)(id->s_dt / id->n_ok);
            s.ti = (float)(id->s_ti / id->n_ok);
            s.q = (id->n_q >= SAMPLE_Q_RATIO * id->n_ok) ? (float)(id->s_q / id->n_q) : -1.0f;
            push_sample(id, &s);
        }
        id->s_te = id->s_tm = id->s_dt = id->s_ti = id->s_q = 0.0;
        id->n_ok = id->n_q = id->n_bad = 0u;
        id->cur_hour = h;
        closed = true;
    }
    if (usable && id->room_age_s <= IDENT_ROOM_MAX_AGE_S) {
        double dt = (double)tdep - (double)tret;
        id->s_te += te;
        id->s_tm += 0.5 * ((double)tdep + (double)tret);
        id->s_dt += dt;
        id->s_ti += id->room;
        id->n_ok++;
        if (ident_flow_ok(id)) {
            /* puissance instantanée : la moyenne de qv.dT n'est pas qv moyen x dT moyen */
            id->s_q += (double)id->flow_m3h * IDENT_KW_PER_M3H_K * dt;
            id->n_q++;
        }
    } else {
        id->n_bad++;
    }
    return closed;
}

/* ======================================================================= */
/*  Ajustement du modèle                                                   */
/* ======================================================================= */

/* Résolution d'un système linéaire n x n (n <= 4), pivot partiel. */
#define LS_MAX 4
static bool solve_n(int n, double m[LS_MAX][LS_MAX], const double v[LS_MAX], double x[LS_MAX])
{
    double a[LS_MAX][LS_MAX + 1];
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n; j++) {
            a[i][j] = m[i][j];
        }
        a[i][n] = v[i];
    }
    for (int c = 0; c < n; c++) {
        int p = c;
        for (int r = c + 1; r < n; r++) {
            if (fabs(a[r][c]) > fabs(a[p][c])) {
                p = r;
            }
        }
        if (fabs(a[p][c]) < 1e-12) {
            return false;
        }
        if (p != c) {
            for (int j = 0; j <= n; j++) {
                double t = a[c][j]; a[c][j] = a[p][j]; a[p][j] = t;
            }
        }
        for (int r = 0; r < n; r++) {
            if (r != c) {
                double f = a[r][c] / a[c][c];
                for (int j = c; j <= n; j++) {
                    a[r][j] -= f * a[c][j];
                }
            }
        }
    }
    for (int i = 0; i < n; i++) {
        x[i] = a[i][n] / a[i][i];
    }
    return true;
}

static bool has_neighbours(const ident_sample_t *s, uint16_t n, uint16_t k)
{
    return k >= 1u && k + 1u < n &&
           s[k - 1u].hour + 1u == s[k].hour && s[k].hour + 1u == s[k + 1u].hour;
}

/* Heure en régime établi côté radiateurs (pas de relance ni de coupure). */
static bool emitter_steady(const ident_sample_t *s, uint16_t n, uint16_t k)
{
    if (!has_neighbours(s, n, k) || s[k].tm - s[k].ti < EM_DTM_MIN_K) {
        return false;
    }
    const ident_sample_t *p = &s[k - 1u], *c = &s[k], *f = &s[k + 1u];
    return fabsf(c->tm - p->tm) < EM_STEADY_TM_K && fabsf(f->tm - c->tm) < EM_STEADY_TM_K &&
           fabsf(f->dt - p->dt) < EM_STEADY_DT_K;
}

/* Puissance émise de l'échantillon k selon le mode. */
static double sample_power(const ident_sample_t *x, uint8_t mode, double n_exp)
{
    if (mode == IDENT_MODE_DEBIT) {
        return x->q;
    }
    double d = (double)x->tm - (double)x->ti;
    return (d > 0.0) ? pow(d, n_exp) : 0.0;
}

/* Mode débit : P = K (Tm - Ti)^n, K par moindres carrés, n par balayage. */
static bool fit_emitter_flow(const ident_sample_t *s, uint16_t n, bld_model_t *out)
{
    double best_sse = -1.0;

    for (float ne = EM_N_MIN; ne <= EM_N_MAX + 1e-4f; ne += EM_N_STEP) {
        double num = 0.0, den = 0.0, sy = 0.0, syy = 0.0;
        uint16_t cnt = 0u;
        for (uint16_t k = 0u; k < n; k++) {
            if (s[k].q <= 0.0f || !emitter_steady(s, n, k)) {
                continue;
            }
            double x = pow((double)s[k].tm - (double)s[k].ti, ne);
            double y = s[k].q;
            num += x * y;
            den += x * x;
            sy += y;
            syy += y * y;
            cnt++;
        }
        if (cnt < EM_MIN_SAMPLES || den <= 0.0) {
            return false;
        }
        double k_em = num / den;
        double sse = syy - k_em * num;
        if (best_sse < 0.0 || sse < best_sse) {
            double sst = syy - sy * sy / cnt;
            best_sse = sse;
            out->n_exp = ne;
            out->k_em = (float)k_em;
            out->n_em = cnt;
            out->r2_em = (sst > 1e-9) ? (float)(1.0 - sse / sst) : 0.0f;
        }
    }
    out->n_identifie = true;
    return true;
}

/* Bâtiment 1R1C : P = UA (Ti - Te) + C dTi/dt - G, Ti mesurée.
 * Avec débit mesuré, P est la puissance livrée par l'eau : une partie est
 * stockée dans l'émetteur (dalle d'un plancher chauffant), d'où le terme
 * supplémentaire + C_em dTm/dt. Sans débit, P est déjà la puissance émise. */
static bool fit_building(const ident_sample_t *s, uint16_t n, uint8_t mode,
                         double n_exp, bld_model_t *out)
{
    const int nr = (mode == IDENT_MODE_DEBIT) ? 4 : 3;
    double xtx[LS_MAX][LS_MAX] = { { 0 } }, xty[LS_MAX] = { 0 }, th[LS_MAX] = { 0 };
    double yy = 0.0, ys = 0.0, ti_sum = 0.0;
    float te_min = 1e9f, te_max = -1e9f;
    uint16_t cnt = 0u;

    for (uint16_t k = 0u; k < n; k++) {
        if (!has_neighbours(s, n, k) || (mode == IDENT_MODE_DEBIT && s[k].q < 0.0f)) {
            continue;
        }
        double x[LS_MAX] = { (double)s[k].ti - (double)s[k].te,
                             0.5 * ((double)s[k + 1u].ti - (double)s[k - 1u].ti),
                             -1.0,
                             0.5 * ((double)s[k + 1u].tm - (double)s[k - 1u].tm) };
        double y = sample_power(&s[k], mode, n_exp);
        for (int i = 0; i < nr; i++) {
            for (int j = 0; j < nr; j++) {
                xtx[i][j] += x[i] * x[j];
            }
            xty[i] += x[i] * y;
        }
        yy += y * y;
        ys += y;
        ti_sum += s[k].ti;
        if (s[k].te < te_min) { te_min = s[k].te; }
        if (s[k].te > te_max) { te_max = s[k].te; }
        cnt++;
    }
    if (cnt < 8u || !solve_n(nr, xtx, xty, th)) {
        return false;
    }
    double sse = yy;
    for (int i = 0; i < nr; i++) {
        sse -= th[i] * xty[i];
    }
    double sst = yy - ys * ys / cnt;
    out->n = cnt;
    out->ua = (float)th[0];
    out->c = (float)th[1];
    out->g = (float)th[2];
    out->c_em = (nr == 4) ? (float)th[3] : 0.0f;
    out->tau_h = (th[0] > 1e-9) ? (float)(th[1] / th[0]) : 0.0f;
    out->ti_moy = (float)(ti_sum / cnt);
    out->te_equilibre = (th[0] > 1e-9) ? out->ti_moy - out->g / out->ua : 0.0f;
    out->r2 = (sst > 1e-12) ? (float)(1.0 - (sse > 0.0 ? sse : 0.0) / sst) : 0.0f;
    out->te_span = te_max - te_min;
    return true;
}

/* Hydraulique apprise : r = dT / P (inverse du débit).
 * r_nom = r des plus forts débits (robinets ouverts), flow_ratio = r max / r min. */
static void fit_hydraulics(const ident_sample_t *s, uint16_t n, bld_model_t *m)
{
    static float r[IDENT_NB_SAMPLES];
    uint16_t cnt = 0u;

    for (uint16_t k = 0u; k < n; k++) {
        /* Débit mesuré : r = 1 / débit, exact sur toutes les heures (le débit
         * nominal n'apparaît parfois qu'en relance, hors régime établi).
         * Sans débit : P vient de la loi d'émission, juste en régime établi. */
        bool flow = (m->mode == IDENT_MODE_DEBIT);
        if (s[k].dt < 0.5f || s[k].tm - s[k].ti < EM_DTM_MIN_K ||
            (flow && s[k].q <= 0.0f) || (!flow && !emitter_steady(s, n, k))) {
            continue;
        }
        double p = sample_power(&s[k], m->mode, m->n_exp);
        if (p <= 0.0) {
            continue;
        }
        /* tri par insertion (au plus 336 valeurs, une fois par nuit) */
        float v = (float)(s[k].dt / p);
        uint16_t j = cnt++;
        while (j > 0u && r[j - 1u] > v) {
            r[j] = r[j - 1u];
            j--;
        }
        r[j] = v;
    }
    if (cnt < EM_MIN_SAMPLES) {
        m->r_nom = 0.0f;
        m->flow_ratio = 0.0f;
        return;
    }
    /* percentiles bas/haut : 5/95 % avec débit mesuré, 10/90 % sans */
    uint16_t div = (m->mode == IDENT_MODE_DEBIT) ? 20u : 10u;
    float lo = r[cnt / div], hi = r[((div - 1u) * cnt) / div];
    m->r_nom = lo;
    m->flow_ratio = (lo > 0.0f) ? hi / lo : 0.0f;
}

bool ident_fit(const ident_sample_t *s, uint16_t n, float n_nom, bld_model_t *out)
{
    uint16_t with_q = 0u;

    memset(out, 0, sizeof(*out));
    if (n > IDENT_NB_SAMPLES) {
        n = IDENT_NB_SAMPLES;
    }
    for (uint16_t k = 0u; k < n; k++) {
        if (s[k].q >= 0.0f) {
            with_q++;
        }
    }
    out->mode = (n > 0u && with_q >= MODE_DEBIT_RATIO * n) ? IDENT_MODE_DEBIT
                                                          : IDENT_MODE_SANS_DEBIT;
    bool em, bld;
    if (out->mode == IDENT_MODE_DEBIT) {
        em = fit_emitter_flow(s, n, out);
        bld = em && fit_building(s, n, out->mode, out->n_exp, out);
    } else {
        /* Sans débit : n retenu s'il améliore nettement le modèle bâtiment,
         * sinon la valeur nominale des émetteurs. */
        bld_model_t t, best;
        bool found = false, nom_ok;
        memset(&best, 0, sizeof(best));
        float r2_nom = -1.0f, r2_min = 1.0f;
        for (float ne = EM_N_MIN; ne <= EM_N_MAX + 1e-4f; ne += EM_N_STEP) {
            memset(&t, 0, sizeof(t));
            if (!fit_building(s, n, out->mode, ne, &t)) {
                continue;
            }
            t.n_exp = ne;
            if (!found || t.r2 > best.r2) {
                best = t;
                found = true;
            }
            r2_min = (t.r2 < r2_min) ? t.r2 : r2_min;
        }
        bld = found;
        em = found;
        if (found) {
            memset(&t, 0, sizeof(t));
            nom_ok = fit_building(s, n, out->mode, n_nom, &t);
            if (nom_ok) {
                r2_nom = t.r2;
            }
            if (!nom_ok ||
                (best.r2 - r2_min >= N_SHARP_R2 && best.r2 - r2_nom >= N_SHARP_R2)) {
                *out = best;
                out->n_identifie = true;
            } else {
                *out = t;
                out->n_exp = n_nom;
                out->n_identifie = false;
            }
            out->mode = IDENT_MODE_SANS_DEBIT;
            out->k_em = 1.0f;
            out->r2_em = 1.0f;     /* loi d'émission imposée */
        }
    }
    if (em && bld) {
        fit_hydraulics(s, n, out);
        out->p_base = out->ua * (20.0f - g_par.t_ext_base) - out->g;
    }
    out->valid = em && bld &&
                 out->n >= IDENT_MIN_SAMPLES && out->te_span >= 5.0f &&
                 out->ua > 0.0f && out->c > 0.0f && out->k_em > 0.0f &&
                 out->r_nom > 0.0f &&
                 out->r2 >= 0.8f && out->r2_em >= 0.9f;
    return out->valid;
}

/* Départ nécessaire pour émettre P à débit nominal : Tdép = Ti + (P/K)^(1/n) + r_nom.P/2. */
static float tdep_for_power(const bld_model_t *m, float ti, float p)
{
    if (p <= 0.0f) {
        return ti;
    }
    return ti + powf(p / m->k_em, 1.0f / m->n_exp) + 0.5f * m->r_nom * p;
}

void ident_curve(const bld_model_t *m, float ti_target,
                 const heating_curve_t *ref, float *y_out)
{
    for (unsigned k = 0u; k < HC_NB_PTS; k++) {
        float p = m->ua * (ti_target - ref->x[k]) - m->g;
        float p_min = 0.01f * m->ua;
        y_out[k] = tdep_for_power(m, ti_target, (p > p_min) ? p : p_min);
    }
}

/* Puissance émise pour un départ donné (bissection, tdep_for_power croissante). */
static float power_for_tdep(const bld_model_t *m, float ti, float t_dep)
{
    float lo = 0.0f, hi = m->ua;
    if (t_dep <= ti) {
        return 0.0f;
    }
    for (int i = 0; i < 40 && tdep_for_power(m, ti, hi) < t_dep; i++) {
        hi *= 2.0f;
    }
    for (int i = 0; i < 40; i++) {
        float mid = 0.5f * (lo + hi);
        if (tdep_for_power(m, ti, mid) > t_dep) {
            hi = mid;
        } else {
            lo = mid;
        }
    }
    return 0.5f * (lo + hi);
}

#define RELANCE_STEP_H  (5.0f / 60.0f)
#define RELANCE_MAX_MIN 600.0f

float ident_relance_min(const bld_model_t *m, float ti, float te, float ti_target,
                        float t_dep_boost)
{
    if (!m->valid || m->c <= 0.0f) {
        return -1.0f;
    }
    float t_min = 0.0f;
    while (ti < ti_target && t_min < RELANCE_MAX_MIN) {
        float p = power_for_tdep(m, ti, t_dep_boost);
        float dti = (p - m->ua * (ti - te) + m->g) / m->c;    /* K/h */
        if (dti <= 0.0f) {
            return RELANCE_MAX_MIN;                            /* inatteignable */
        }
        ti += dti * RELANCE_STEP_H;
        t_min += RELANCE_STEP_H * 60.0f;
    }
    return t_min;
}

bool ident_apply_curve(const bld_model_t *m, circuit_par_t *cp)
{
    if (!m->valid) {
        return false;
    }
    heating_curve_t c = cp->curve;
    for (unsigned k = 0u; k < HC_NB_PTS; k++) {
        float step = clampf(0.5f * (m->curve_y[k] - c.y[k]), -CURVE_STEP_MAX_K, CURVE_STEP_MAX_K);
        c.y[k] = clampf(c.y[k] + step, cp->t_dep_min, cp->t_dep_max);
        if (k > 0u && c.y[k] > c.y[k - 1u]) {
            c.y[k] = c.y[k - 1u];     /* courbe décroissante avec T ext */
        }
    }
    cp->curve = c;
    return true;
}

/* ======================================================================= */
/*  Essai au relais                                                        */
/* ======================================================================= */

#define AT_RELAY_PCT     15.0f
#define AT_HYST_K        0.3f
#define AT_STABLE_S      300u
#define AT_WAIT_MAX_S    1800u
#define AT_TIMEOUT_S     5400u
#define AT_CYCLES        5u

void autotune_restart(autotune_t *at)
{
    uint8_t left = at->essais_restants;
    memset(at, 0, sizeof(*at));
    at->state = AT_ATTENTE;
    at->d = AT_RELAY_PCT;
    at->eps = AT_HYST_K;
    at->essais_restants = left;
}

void autotune_start(autotune_t *at)
{
    at->essais_restants = AT_ESSAIS_AUTO;
    autotune_restart(at);
}

void autotune_fail(autotune_t *at, at_raison_t raison)
{
    if (autotune_running(at)) {
        at->state = AT_ECHEC;
        at->raison = (uint8_t)raison;
        at->relance_cnt = 0u;
    }
}

/* Arrêt définitif (circuit sans vanne, demande de l'exploitant). */
void autotune_abort(autotune_t *at)
{
    autotune_fail(at, AT_RAISON_CONDITIONS);
    at->essais_restants = 0u;
}

bool autotune_running(const autotune_t *at)
{
    return at->state == AT_ATTENTE || at->state == AT_ESSAI;
}

static void autotune_finish(autotune_t *at)
{
    float amp = 0.0f, pmin = 1e9f, pmax = 0.0f, per = 0.0f;
    /* le premier cycle (transitoire) est écarté */
    for (unsigned i = 1u; i < AT_CYCLES; i++) {
        amp += at->amp[i];
        per += at->per[i];
        pmin = (at->per[i] < pmin) ? at->per[i] : pmin;
        pmax = (at->per[i] > pmax) ? at->per[i] : pmax;
    }
    amp /= (float)(AT_CYCLES - 1u);
    per /= (float)(AT_CYCLES - 1u);
    if (amp <= at->eps * 1.05f) {
        autotune_fail(at, AT_RAISON_AMPLITUDE);
        return;
    }
    if (pmax > 1.3f * pmin) {
        autotune_fail(at, AT_RAISON_IRREGULIER);
        return;
    }
    at->ku = 4.0f * at->d / (3.14159265f * sqrtf(amp * amp - at->eps * at->eps));
    at->pu = per;
    at->kp = clampf(at->ku / 3.2f, 0.3f, 30.0f);     /* Tyreus-Luyben */
    at->ti = clampf(2.2f * per, 20.0f, 1800.0f);
    at->dp_ref = (at->dp_n > 0u) ? at->dp_sum / (float)at->dp_n : 0.0f;
    at->state = AT_OK;
}

float autotune_step(autotune_t *at, float sp, float y, float u_pi, float dp, bool usable)
{
    if (!autotune_running(at)) {
        return u_pi;
    }
    if (!usable) {
        autotune_fail(at, AT_RAISON_CONDITIONS);
        return u_pi;
    }
    if (at->state == AT_ATTENTE) {
        at->t++;
        at->t_stable = (fabsf(sp - y) < 1.0f) ? at->t_stable + 1u : 0u;
        if (at->t_stable >= AT_STABLE_S || at->t >= AT_WAIT_MAX_S) {
            at->state = AT_ESSAI;
            at->u0 = u_pi;
            at->sp = sp;
            at->t = 0u;
            at->hi = (y < sp);
            at->ymax = y;
            at->ymin = y;
        }
        return u_pi;
    }

    at->t++;
    at->dp_sum += dp;
    at->dp_n++;
    if (y > at->ymax) { at->ymax = y; }
    if (y < at->ymin) { at->ymin = y; }

    float err = at->sp - y;
    if (at->hi && err < -at->eps) {
        at->hi = false;
    } else if (!at->hi && err > at->eps) {
        at->hi = true;
        if (at->t_last_hi > 0u && at->n_cycles < AT_CYCLES) {
            at->per[at->n_cycles] = (float)(at->t - at->t_last_hi);
            at->amp[at->n_cycles] = 0.5f * (at->ymax - at->ymin);
            at->n_cycles++;
        }
        at->t_last_hi = at->t;
        at->ymax = y;
        at->ymin = y;
        if (at->n_cycles >= AT_CYCLES) {
            autotune_finish(at);
            return at->u0;
        }
    }
    if (at->t > AT_TIMEOUT_S) {
        autotune_fail(at, AT_RAISON_DELAI);
        return at->u0;
    }
    return clampf(at->u0 + (at->hi ? at->d : -at->d), 0.0f, 100.0f);
}
