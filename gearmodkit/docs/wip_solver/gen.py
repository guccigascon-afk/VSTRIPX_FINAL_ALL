import re
s=open('../tk/gmk_dk_tubes.h').read()
# ---- split class body
body=s[s.index('struct TubePair {'):]
L=body
def cut(a,b):
    i=L.index(a); j=L.index(b,i); return L[i:j]
grid=cut('    // conduction part','    template <int NP> TKF void eval')
ev=cut('    template <int NP> TKF void eval','    GMK_AVX2_FN void lowScreen')
kmul=cut('    template <int NP> TKF void Kmul','    // (I + K J)')
solve=cut('    // (I + K J)','    // returns false: not converged')
newton=cut('    // returns false: not converged','    void setup(')
ports=cut('    template <int NP> TKF void ports','    // s\' and y of one channel')
state=cut("    // s' and y of one channel",'    template <int NP, int RV> GMK_AVX2_FN bool stepN')
fields=['Kd','Ko','imu','ex','ikg1','ikg2','kp','ikp','kvb','ikvb','gg','xi','cg','icg','w','v0','v1','v2','cur','q0','q1','q2','Js','hot','hist','iters','solves','fb','Pc','Sc','ns']
def conv(t):
    t=t.replace('using namespace tk; ','').replace('using namespace tk;','').replace(' const noexcept',' noexcept').replace('static TKF','TKF')
    t=re.sub(r'TKF (void|bool) (\w+)\(',r'TKF \1 \2(T& K, ',t).replace('(T& K, )','(T& K)').replace('K, D4 A[3][7])','K, D4 A[3][7])')
    for f in fields:
        if f in('w','ns','hot','hist','iters','solves','fb','ex','cg','kp','gg','xi'): t=re.sub(r'(?<![\w.\]])'+f+r'(?=[\)\[\s;,+]|$)', 'K.'+f, t) if f!='ex' else re.sub(r'ld\(ex\)','ld(K.ex)',t)
        else: t=re.sub(r'(?<![\w.])'+f+r'(?=[\)\[\s;,])','K.'+f,t)
    for f in ('grid','eval<NP>','Kmul<NP>','solve<NP>','elim<NP, NP \\+ 1>','elim<NP, 1>','lowScreen'):
        t=re.sub(r'(?<!void )(?<!\w)('+f+r')\(',r'\1(K, ',t)
    m={'_mm256_setzero_pd()':'zero()','_mm256_and_pd':'band','_mm256_movemask_pd':'mmask','_mm256_max_pd':'vmax','_mm256_min_pd':'vmin','_mm256_sqrt_pd':'vsqrt','_mm256_store_pd':'st'}
    t=re.sub(r'_mm256_cmp_pd\((.*?), (_CMP_\w+)\)',lambda x:{'_CMP_GT_OQ':'gt','_CMP_LT_OQ':'lt','_CMP_LE_OQ':'le','_CMP_NLT_UQ':'nlt'}[x[2]]+'('+x[1]+')',t)
    for a,b in m.items(): t=t.replace(a,b)
    t=re.sub(r'_mm256_permute2f128_pd\((\w+), (\w+), 0x20\)',r'lolo(\1, \2)',t); t=re.sub(r'_mm256_permute2f128_pd\((\w+), (\w+), 0x31\)',r'hihi(\1, \2)',t)
    return t
open('conv.txt','w').write('\n'.join(map(conv,(grid,ev,kmul,solve,newton,ports,state))))
