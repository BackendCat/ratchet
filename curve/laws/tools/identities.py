"""Print the two cofactor lists for lemmas/Identities.antt.
Adapted from Mike Kelly, rattle-ed448/tools/edwards_identities.py (MIT). No generated result is trusted.
"""
import sys
from collections import defaultdict


class P:
    __slots__ = ("t",)
    def __init__(self, t=None):
        self.t = {k: v for k, v in (t or {}).items() if v != 0}
    @staticmethod
    def var(name):
        return P({((name, 1),): 1})
    @staticmethod
    def const(c):
        return P({(): c})
    def __add__(self, o):
        o = lift(o)
        r = defaultdict(int, self.t)
        for k, v in o.t.items():
            r[k] += v
        return P(r)
    __radd__ = __add__
    def __neg__(self):
        return P({k: -v for k, v in self.t.items()})
    def __sub__(self, o):
        return self + (-lift(o))
    def __rsub__(self, o):
        return lift(o) - self
    def __mul__(self, o):
        o = lift(o)
        r = defaultdict(int)
        for k1, v1 in self.t.items():
            for k2, v2 in o.t.items():
                r[mmul(k1, k2)] += v1 * v2
        return P(r)
    __rmul__ = __mul__
    def coeff(self, name, e):
        """The coefficient of name^e, as a polynomial in the other variables."""
        r = {}
        for k, v in self.t.items():
            d = dict(k)
            if d.get(name, 0) == e:
                d.pop(name, None)
                r[tuple(sorted(d.items()))] = v
        return P(r)
    def __len__(self):
        return len(self.t)

def lift(o):
    return o if isinstance(o, P) else P.const(o)

def mmul(a, b):
    d = dict(a)
    for n, e in b:
        d[n] = d.get(n, 0) + e
    return tuple(sorted(d.items()))

def show(T):
    """AnTT text: a sum of coefficient * atoms."""
    if not T.t:
        return "0"
    terms = []
    for k in sorted(T.t, key=lambda k: (-sum(e for _, e in k), k)):
        c = T.t[k]
        atoms = []
        for n, e in k:
            atoms += [n] * e
        cs = str(c) if c > 0 else f"(p - {-c})"
        if atoms:
            body = " * ".join(atoms)
            terms.append(body if c == 1 else f"{cs} * {body}")
        else:
            terms.append(cs)
    return " + ".join(terms)

ORDER = ["d", "x", "y", "x1", "y1", "x2", "y2", "X", "Y", "Z", "X1", "Y1", "Z1", "X2", "Y2", "Z2"]
def lead(T):
    def key(k):
        dd = dict(k)
        return tuple(dd.get(n, 0) for n in ORDER)
    k = max(T.t, key=key)
    return k, T.t[k]

def divide(R, C):
    """Exact division of R by C (raises if not divisible)."""
    q = P()
    r = R
    lk, lc = lead(C)
    ld = dict(lk)
    while r.t:
        k, c = lead(r)
        dk = dict(k)
        if all(dk.get(n, 0) >= e for n, e in ld.items()) and c % lc == 0:
            m = {n: dk.get(n, 0) - ld.get(n, 0) for n in set(dk) | set(ld)}
            term = P({tuple(sorted((n, e) for n, e in m.items() if e)): c // lc})
            q = q + term
            r = r - term * C
        else:
            raise ValueError("not divisible")
    return q


P_255 = 2**255 - 19
D_255 = 121665 * pow(121666, -1, P_255) % P_255
if "--twist" in sys.argv:
    D_255 = pow(D_255, -1, P_255)


def numeric(F):
    """F with d := 121665/121666, its coefficients modulo p."""
    r = {}
    for k, v in F.t.items():
        dd = dict(k)
        ex = dd.pop("d", 0)
        kk = tuple(sorted(dd.items()))
        r[kk] = (r.get(kk, 0) + v * pow(D_255, ex, P_255)) % P_255
    return P({k: v for k, v in r.items() if v})


def modp(F):
    return P({k: v % P_255 for k, v in F.t.items() if v % P_255})


def reduce_curves(F):
    """F = q1 C1 + q2 C2 + q3 C3 + R over GF(p), C_i = x_i^2 + y_i^2 - 1 - d x_i^2 y_i^2, by the rule
    x_i^2 y_i^2 -> (x_i^2 + y_i^2 - 1)/d. The leading terms x_i^2 y_i^2 share no variable, so the
    C_i are a Groebner basis, and R is 0 exactly when F is in their ideal."""
    p, dinv = P_255, pow(D_255, P_255 - 2, P_255)
    F = dict(F.t)
    qs = [dict(), dict(), dict()]
    R = {}
    while F:
        k = max(F, key=lambda k: (sum(e for _, e in k), k))
        c = F.pop(k)
        dk = dict(k)
        for i in range(3):
            xn, yn = f"x{i + 1}", f"y{i + 1}"
            if dk.get(xn, 0) >= 2 and dk.get(yn, 0) >= 2:
                m = dict(dk)
                m[xn] -= 2
                m[yn] -= 2
                mk = tuple(sorted((n, e) for n, e in m.items() if e))
                qs[i][mk] = (qs[i].get(mk, 0) - c * dinv) % p
                cd = c * dinv % p
                for dx, dy, sgn in [(2, 0, 1), (0, 2, 1), (0, 0, -1)]:
                    mm = dict(m)
                    mm[xn] = mm.get(xn, 0) + dx
                    mm[yn] = mm.get(yn, 0) + dy
                    mmk = tuple(sorted((n, e) for n, e in mm.items() if e))
                    F[mmk] = (F.get(mmk, 0) + sgn * cd) % p
                    if F[mmk] == 0:
                        del F[mmk]
                break
        else:
            R[k] = c
    return [P({k: v for k, v in q.items() if v}) for q in qs], P(R)


def V(names):
    return [P.var(n) for n in names.split()]


def main():
    show_all = "--print" in sys.argv
    checks = []
    x1, y1, x2, y2, d = V("x1 y1 x2 y2 d")
    # Identities.antt, assoc-x-core and assoc-y-core: (N_L D_R - N_R D_L) M, with a, b = P1 + P2 and
    # c, e = P2 + P3, is a combination of the relations a Dx12 - N1_12 (and b, c, e) and of the
    # three curve equations.
    x3, y3, a, b, c, e = V("x3 y3 a b c e")

    def parts(xa, ya, xb, yb):
        tt = d*xa*xb*ya*yb
        return xa*yb + xb*ya, ya*yb - xa*xb, 1 + tt, 1 - tt
    n1_12, n2_12, dx_12, dy_12 = parts(x1, y1, x2, y2)
    n1_23, n2_23, dx_23, dy_23 = parts(x2, y2, x3, y3)
    nlx, nly, dlx, dly = parts(a, b, x3, y3)
    nrx, nry, drx, dry = parts(x1, y1, c, e)
    Mm = dx_12*dy_12*dx_23*dy_23
    asubs = [("a", n1_12, dx_12), ("b", n2_12, dy_12), ("c", n1_23, dx_23), ("e", n2_23, dy_23)]
    curves = [x*x + y*y - 1 - d*x*x*y*y for x, y in [(x1, y1), (x2, y2), (x3, y3)]]
    for name, Gg in [("x", nlx*drx - nrx*dlx), ("y", nly*dry - nry*dly)]:
        F = Gg*Mm
        print(name, len(numeric(F)), max(sum(j for _,j in k) for k in numeric(F).t))
        rcofs = []
        for vname, Nn, Dd in asubs:
            q = divide(F.coeff(vname, 1), Dd)
            rcofs.append(q)
            F = q*Nn + F.coeff(vname, 0)
        ccofs, R = reduce_curves(numeric(F))
        rels = [P.var(vname)*Dd - Nn for vname, Nn, Dd in asubs]
        total = modp(numeric(sum((q*r for q, r in zip(rcofs, rels)), P())) + sum((q*numeric(Cc) for q, Cc in zip(ccofs, curves)), P())
                     - numeric(Gg*Mm))
        checks.append((f"assoc-{name}-core", not R.t and not total.t))
        if show_all:
            print(f"assoc-{name}-core =", "[ " + ", ".join([show(q) for q in rcofs] + [show(q) for q in ccofs]) + " ]")
    bad = 0
    for name, ok in checks:
        print(("ok   " if ok else "FAIL ") + name)
        bad += not ok
    if bad:
        print(f"{bad} identities FAIL")
        return 1
    print("all identities hold")
    return 0


if __name__ == "__main__":
    sys.exit(main())
