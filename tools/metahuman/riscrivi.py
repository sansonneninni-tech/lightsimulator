# riscrive i file dei capi già simulati (maschera della pelle) senza rifare la simulazione: python3 riscrivi.py capi...
import pickle, sys, garments as G
st = pickle.load(open(G.W + 'stato.pkl', 'rb'))
for sex in ('donna', 'uomo'):
    dn = pickle.load(open(G.W + f'caduti-{sex}.pkl', 'rb'))
    for n in sys.argv[1:]: print(sex, n, G.finish(n, sex, st[sex], *dn[n]))
