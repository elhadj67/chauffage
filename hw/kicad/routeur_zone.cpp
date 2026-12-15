// routeur_zone.cpp - Routeur de labyrinthe sur une fenêtre de carte, avec négociation entre les nouvelles pistes
// (PathFinder). Le cuivre existant est fixe. Piloté par routeur_zone.py. Compiler : g++ -O2 -o routeur_zone routeur_zone.cpp
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <queue>
#include <string>
#include <vector>
using namespace std;
struct P { double x, y; };
struct Item { int mask, net; double clr; bool cap; vector<P> p; double r; bool smd; bool via; };
struct Net { int id; double w, c; int plane; string name; vector<vector<array<double, 3>>> term; vector<Item> route;
             vector<array<double, 5>> seg; vector<P> via; bool ok = false; int fails = 0; };
int NX, NY, NL = 6; double X0, Y0, ST, VR, VCOST; int allow[6]; double wx0, wy0, wx1, wy1; double lcost[6];
double bx0, by0, bx1, by1;                                   // zone du BGA : isolement de base
vector<Item> items; vector<Net> nets;
vector<uint8_t> hard, vhard, soft, vsoft; vector<float> hist, vhist, D; vector<uint8_t> par;
inline size_t id(int l, int x, int y) { return ((size_t)l * NY + y) * NX + x; }
double dseg(double x, double y, const P &a, const P &b) {
  double dx = b.x - a.x, dy = b.y - a.y, L = dx * dx + dy * dy, t = L > 0 ? ((x - a.x) * dx + (y - a.y) * dy) / L : 0;
  t = max(0., min(1., t)); return hypot(x - a.x - t * dx, y - a.y - t * dy); }
double dist(const Item &it, double x, double y) {
  if (it.cap) return dseg(x, y, it.p[0], it.p[1]) - it.r;
  bool in = false; double d = 1e9; size_t n = it.p.size();
  for (size_t i = 0, j = n - 1; i < n; j = i++) { const P &a = it.p[i], &b = it.p[j];
    if ((a.y > y) != (b.y > y) && x < (b.x - a.x) * (y - a.y) / (b.y - a.y) + a.x) in = !in; d = min(d, dseg(x, y, a, b)); }
  return in ? -d : d; }
template <class F> void stamp(const Item &it, double ext, F f) {
  double a = 1e9, b = -1e9, c = 1e9, d = -1e9; for (auto &q : it.p) { a = min(a, q.x); b = max(b, q.x); c = min(c, q.y); d = max(d, q.y); }
  double e = ext + (it.cap ? it.r : 0);
  int i0 = max(0, (int)floor((a - e - X0) / ST)), i1 = min(NX - 1, (int)ceil((b + e - X0) / ST));
  int j0 = max(0, (int)floor((c - e - Y0) / ST)), j1 = min(NY - 1, (int)ceil((d + e - Y0) / ST));
  for (int j = j0; j <= j1; j++) for (int i = i0; i <= i1; i++) if (dist(it, X0 + i * ST, Y0 + j * ST) < ext - 1e-6) f(i, j); }
double clr(const Net &n, const Item &it) {
  const P &q = it.p[0]; if (q.x > bx0 && q.x < bx1 && q.y > by0 && q.y < by1) return 0.1001; return max(n.c, it.clr) + 1e-4; }
void build(Net &n) {
  fill(hard.begin(), hard.end(), 0); fill(vhard.begin(), vhard.end(), 0); fill(soft.begin(), soft.end(), 0); fill(vsoft.begin(), vsoft.end(), 0);
  for (auto &it : items) {
    if (it.net == n.id) { if (it.via) stamp(it, it.r > 0.25 ? 0.2 : 0.25, [&](int i, int j) { vhard[(size_t)j * NX + i] = 1; });
      else if (it.smd) stamp(it, VR, [&](int i, int j) { vhard[(size_t)j * NX + i] = 1; }); continue; }
    double c = clr(n, it);
    for (int l = 0; l < NL; l++) if (it.mask >> l & 1) stamp(it, c + n.w / 2, [&](int i, int j) { hard[id(l, i, j)] = 1; });
    stamp(it, c + VR, [&](int i, int j) { vhard[(size_t)j * NX + i] = 1; }); }
  for (int l = 0; l < NL; l++) for (int j = 0; j < NY; j++) for (int i = 0; i < NX; i++) {
    double x = X0 + i * ST, y = Y0 + j * ST; bool win = x > wx0 && x < wx1 && y > wy0 && y < wy1;
    if (!allow[l] || (allow[l] == 2 && !win)) hard[id(l, i, j)] = 1; }
  for (auto &m : nets) if (&m != &n) for (auto &it : m.route) { double c = max(n.c, m.c) + 1e-4;
    for (int l = 0; l < NL; l++) if (it.mask >> l & 1) stamp(it, c + n.w / 2, [&](int i, int j) { auto &s = soft[id(l, i, j)]; if (s < 200) s++; });
    stamp(it, c + VR, [&](int i, int j) { auto &s = vsoft[(size_t)j * NX + i]; if (s < 200) s++; }); } }
const int DX[8] = {1, 1, 0, -1, -1, -1, 0, 1}, DY[8] = {0, 1, 1, 1, 0, -1, -1, -1};
bool routeNet(Net &n, double pf) {
  build(n); n.route.clear(); n.seg.clear(); n.via.clear(); n.ok = true;
  vector<vector<size_t>> T; vector<uint8_t> dummy;
  for (auto &t : n.term) { vector<size_t> v; for (auto &q : t) { double a = (q[1] - X0) / ST, e = (q[2] - Y0) / ST;       // les mailles qui entourent le point
      for (int i = floor(a + 0.02); i <= ceil(a - 0.02); i++) for (int j = floor(e + 0.02); j <= ceil(e - 0.02); j++)
        if (i > 0 && j > 0 && i < NX - 1 && j < NY - 1) v.push_back(id((int)q[0], i, j)); }
    sort(v.begin(), v.end()); v.erase(unique(v.begin(), v.end()), v.end());
    if (v.empty()) { n.ok = false; return false; }
    vector<size_t> lib; for (size_t q : v) if (!hard[q]) lib.push_back(q);      // départs où la piste tient vraiment
    T.push_back(lib.empty() ? v : lib); }
  vector<size_t> src = T[0]; vector<int> left; for (size_t k = 1; k < T.size(); k++) left.push_back(k);
  vector<uint8_t> goal(hard.size(), 0); size_t pl = (size_t)NX * NY;
  while (!left.empty() || n.plane == 1) {
    fill(D.begin(), D.end(), 1e30f); fill(goal.begin(), goal.end(), 0); double gx0 = 1e9, gx1 = -1e9, gy0 = 1e9, gy1 = -1e9;
    for (int k : left) for (size_t q : T[k]) { goal[q] = k + 1; int i = q % pl % NX, j = q % pl / NX; gx0 = min(gx0, (double)i); gx1 = max(gx1, (double)i); gy0 = min(gy0, (double)j); gy1 = max(gy1, (double)j); }
    auto H = [&](int i, int j) { if (n.plane == 1) return 0.f; double a = max(0., max(gx0 - i, i - gx1)), b = max(0., max(gy0 - j, j - gy1)); return (float)((max(a, b) + 0.414 * min(a, b)) * ST * 0.999); };
    priority_queue<pair<float, size_t>, vector<pair<float, size_t>>, greater<>> Q;
    for (size_t q : src) { D[q] = 0; par[q] = 99; Q.push({H(q % pl % NX, q % pl / NX), q}); }
    size_t end = SIZE_MAX; bool endvia = false;
    while (!Q.empty()) { auto [f, u] = Q.top(); Q.pop(); int l = u / pl, i = u % pl % NX, j = u % pl / NX; float d = D[u]; if (f > d + H(i, j) + 1e-4) continue;
      if (goal[u]) { end = u; break; }
      size_t c2 = (size_t)j * NX + i;
      if (n.plane == 1 && !vhard[c2] && !vsoft[c2] && d > 0) { end = u; endvia = true; break; }
      for (int k = 0; k < 8; k++) { int a = i + DX[k], b = j + DY[k]; if (a < 0 || b < 0 || a >= NX || b >= NY) continue; size_t v = id(l, a, b);
        if (hard[v] && !goal[v]) continue; 
        float s = (k & 1 ? 1.4142f : 1.f) * ST * (lcost[l] + hist[v] + pf * soft[v]); if (par[u] < 8 && par[u] != k) s += 0.02f * min((par[u] - k + 8) % 8, (k - par[u] + 8) % 8);
        if (d + s < D[v]) { D[v] = d + s; par[v] = k; Q.push({D[v] + H(a, b), v}); } }
      if (!vhard[c2]) for (int m = 0; m < NL; m++) if (m != l && allow[m]) { size_t v = id(m, i, j); if (hard[v] && !goal[v]) continue;
        float s = VCOST + vhist[c2] + pf * vsoft[c2] * 0.6f; if (d + s < D[v]) { D[v] = d + s; par[v] = 10 + l; Q.push({D[v] + H(i, j), v}); } } }
    if (end == SIZE_MAX) { n.ok = false; break; }
    vector<size_t> path; size_t u = end; if (endvia) { n.via.push_back({X0 + (u % pl % NX) * ST, Y0 + (u % pl / NX) * ST}); }
    while (true) { path.push_back(u); int k = par[u]; if (k == 99) break; int l = u / pl, i = u % pl % NX, j = u % pl / NX;
      if (k >= 10) { n.via.push_back({X0 + i * ST, Y0 + j * ST}); u = id(k - 10, i, j); } else u = id(l, i - DX[k], j - DY[k]); }
    size_t a = 0; while (a + 1 < path.size()) { int l = path[a] / pl; if ((int)(path[a + 1] / pl) != l) { a++; continue; } size_t b = a + 1;
      auto dir = [&](size_t k) { return make_pair((int)(path[k + 1] % pl % NX) - (int)(path[k] % pl % NX), (int)(path[k + 1] % pl / NX) - (int)(path[k] % pl / NX)); };
      auto d0 = dir(a); while (b + 1 < path.size() && (int)(path[b + 1] / pl) == l && dir(b) == d0) b++;
      n.seg.push_back({(double)l, X0 + (path[a] % pl % NX) * ST, Y0 + (path[a] % pl / NX) * ST, X0 + (path[b] % pl % NX) * ST, Y0 + (path[b] % pl / NX) * ST}); a = b; }
    if (n.plane == 1) break;
    int g = goal[end] - 1; left.erase(find(left.begin(), left.end(), g)); src.insert(src.end(), path.begin(), path.end()); src.insert(src.end(), T[g].begin(), T[g].end()); }
  for (auto &s : n.seg) n.route.push_back({1 << (int)s[0], n.id, n.c, true, {{s[1], s[2]}, {s[3], s[4]}}, n.w / 2, false, false});
  for (auto &v : n.via) n.route.push_back({63, n.id, n.c, true, {v, v}, VR, false, true});
  return n.ok; }
int main(int c, char **v) {
  FILE *f = fopen(v[1], "r"); int maxit = atoi(v[3]); int ni, nn; char nm[200];
  fscanf(f, "%lf %lf %d %d %lf %lf %lf", &X0, &Y0, &NX, &NY, &ST, &VR, &VCOST); for (int i = 0; i < 6; i++) fscanf(f, "%d %lf", allow + i, lcost + i);
  fscanf(f, "%lf %lf %lf %lf %lf %lf %lf %lf", &wx0, &wy0, &wx1, &wy1, &bx0, &by0, &bx1, &by1);
  fscanf(f, "%d", &ni); for (int k = 0; k < ni; k++) { Item it; int cap, np, smd, via; fscanf(f, "%d %d %lf %d %lf %d %d %d", &it.mask, &it.net, &it.clr, &cap, &it.r, &smd, &via, &np); it.cap = cap; it.smd = smd; it.via = via; it.p.resize(np); for (auto &q : it.p) fscanf(f, "%lf %lf", &q.x, &q.y); items.push_back(it); }
  fscanf(f, "%d", &nn); for (int k = 0; k < nn; k++) { Net n; int nt; fscanf(f, "%199s %d %lf %lf %d %d", nm, &n.id, &n.w, &n.c, &n.plane, &nt); n.name = nm; n.term.resize(nt); for (auto &t : n.term) { int ns; fscanf(f, "%d", &ns); t.resize(ns); for (auto &q : t) fscanf(f, "%lf %lf %lf", &q[0], &q[1], &q[2]); } nets.push_back(n); }
  fclose(f); size_t N = (size_t)NX * NY * NL; hard.resize(N); soft.resize(N); hist.assign(N, 0); D.resize(N); par.resize(N); vhard.resize((size_t)NX * NY); vsoft.resize((size_t)NX * NY); vhist.assign((size_t)NX * NY, 0);
  printf("%d objets, %d nets, grille %d x %d\n", ni, nn, NX, NY); fflush(stdout);
  double pf = 0.5; vector<char> todo(nn, 1);
  for (int it = 1; it <= maxit; it++) { for (int k = 0; k < nn; k++) if (todo[k]) routeNet(nets[k], pf);
    int conf = 0, bad = 0; fill(todo.begin(), todo.end(), 0);
    for (int a = 0; a < nn; a++) { if (!nets[a].ok) { bad++; todo[a] = 1; }
      for (int b = a + 1; b < nn; b++) if (nets[a].id != nets[b].id) { double cl = max(nets[a].c, nets[b].c); bool hit = false;
        for (auto &p : nets[a].route) for (auto &q : nets[b].route) if (p.mask & q.mask) { double L = hypot(p.p[1].x - p.p[0].x, p.p[1].y - p.p[0].y); int m = max(1, (int)(L / ST * 1.01)); bool h = false;
            for (int k = 0; k <= m; k++) { double x = p.p[0].x + (p.p[1].x - p.p[0].x) * k / m, y = p.p[0].y + (p.p[1].y - p.p[0].y) * k / m; if (dist(q, x, y) < cl + p.r - 1e-3) { h = true; hit = true;
                int i = lround((x - X0) / ST), j = lround((y - Y0) / ST); for (int dj = -2; dj <= 2; dj++) for (int di = -2; di <= 2; di++) { int ii = i + di, jj = j + dj; if (ii < 0 || jj < 0 || ii >= NX || jj >= NY) continue; for (int l = 0; l < NL; l++) if ((p.mask & q.mask) >> l & 1) hist[id(l, ii, jj)] += 0.4f; if (p.via || q.via) vhist[(size_t)jj * NX + ii] += 0.3f; } } } (void)h; }
        if (hit) { conf++; todo[a] = todo[b] = 1; if (it % 10 == 0) printf(" [%s/%s]", nets[a].name.c_str(), nets[b].name.c_str()); } } }
    printf("tour %d : %d conflits, %d echecs", it, conf, bad); for (auto &n : nets) if (!n.ok && it % 5 == 1) printf(" %s", n.name.c_str()); printf("\n"); fflush(stdout);
    pf = min(60., pf * 1.45); if (!conf && (!bad || it > 8)) break; }
  f = fopen(v[2], "w"); for (auto &n : nets) { for (auto &s : n.seg) fprintf(f, "T %d %g %d %.4f %.4f %.4f %.4f\n", n.id, n.w, (int)s[0], s[1], s[2], s[3], s[4]); for (auto &q : n.via) fprintf(f, "V %d %.4f %.4f\n", n.id, q.x, q.y); } fclose(f); }
