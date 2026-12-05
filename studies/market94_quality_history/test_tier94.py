from tier94 import prepare_panel, panel, ROOT

def test_each_tier_shop_keeps_model():
    _, pool, backends, settings = prepare_panel()
    cfg = panel.materialize(panel.load_config(str(ROOT/'configs/seller_contracts/market94.yaml')))
    cfg['fraud'].update(strategy='static', q_downgrade_static=1.)
    hits=set()
    def check(i,r,good):
        if r['attack_mode']=='downgrade':
            assert r['actual_model']==r['claimed_model'] and r['actual_tokens']<=128
            assert not good
            hits.add(r['seller_id'])
    for s in cfg['sellers']:
        if s.get('contract_type')=='tier':
            panel.evaluate(dict(cfg,sellers=[s]),pool,backends,520,'risk',1.,settings,True,check)
    assert len(hits)==9
