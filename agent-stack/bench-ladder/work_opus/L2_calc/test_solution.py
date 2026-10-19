from solution import Calc
def test_cases():
    c = Calc()
    cases = {"2+3*4":14,"(2+3)*4":20,"10/4":2.5,"2*(3+4)-1":13,"1+2+3":6,
             "2*3*4":24,"(1+2)*(3+4)":21,"10-2-3":5,"8/2/2":2,"-5+3":-2}
    for expr,exp in cases.items():
        got = c.eval(expr)
        assert abs(got-exp)<1e-9, (expr, got, exp)
