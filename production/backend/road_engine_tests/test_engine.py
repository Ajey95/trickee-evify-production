from dataclasses import replace
from datetime import datetime, timedelta, timezone
import pytest

try:
    from app.road_engine import *
except ImportError:
    pytest.fail('road engine contract not implemented', pytrace=False)

NOW = datetime(2026, 12, 8, 16, tzinfo=timezone.utc)

def source():
    return Dataset('fixture-v1', 'a'*64, 'b'*64, 'c'*64, 'd'*64, NOW-timedelta(days=1), NOW, '2026f')

def network(extra=''):
    xml = '''<osm version="0.6"><node id="1" lat="21.18" lon="72.82"/><node id="2" lat="21.18" lon="72.821"/><node id="3" lat="21.18" lon="72.822"/>
    <way id="10"><nd ref="1"/><nd ref="2"/><nd ref="3"/><tag k="highway" v="residential"/></way>''' + extra + '</osm>'
    return Network.from_xml(xml.encode(), source())

def test_rebuilding_old_source_cannot_refresh_seven_day_expiry():
    ds = replace(source(), source_at=NOW-timedelta(days=8), built_at=NOW)
    assert ds.unavailable(NOW) == 'source_expired'

def test_unknown_class_is_unavailable_instead_of_using_auto():
    assert network().access(10, 'bicycle', True) == 'unknown_class'

def test_oneway_reverse_and_class_override_are_withheld():
    n = network('<way id="20"><nd ref="1"/><nd ref="2"/><tag k="highway" v="residential"/><tag k="oneway" v="yes"/><tag k="moped" v="no"/></way>')
    assert n.access(20, 'motor_scooter', True) == 'class_access_denied'
    assert n.access(20, 'motorcycle', False) == 'wrong_direction'
    assert n.access(20, 'motorcycle', True) is None

def test_complete_index_retains_private_road_as_competitor():
    n = network('<node id="4" lat="21.18003" lon="72.82"/><node id="5" lat="21.18003" lon="72.822"/><way id="20"><nd ref="4"/><nd ref="5"/><tag k="highway" v="service"/><tag k="access" v="private"/><tag k="layer" v="1"/><tag k="bridge" v="yes"/></way>')
    assert {s.way_id for s in n.nearby(Point(72.821,21.18),10)} == {10,20}
    assert n.ways[20].tags['layer'] == '1'
    assert 'layer' not in n.ways[10].tags

def test_conditional_on_node_or_turn_is_never_silently_allowed():
    n = network('<node id="4" lat="21.181" lon="72.821"><tag k="motor_vehicle:conditional" v="no @ (Mo-Fr)"/></node><way id="20"><nd ref="2"/><nd ref="4"/><tag k="highway" v="residential"/></way><relation id="30"><member type="way" ref="10" role="from"/><member type="node" ref="2" role="via"/><member type="way" ref="20" role="to"/><tag k="type" v="restriction"/><tag k="restriction:conditional" v="no_right_turn @ (Mo-Fr)"/></relation>')
    assert n.access(20,'auto',True) == 'conditional_unresolved'
    assert n.check_turns((10,20),'auto') == 'conditional_unresolved'

def test_missing_road_node_rejects_complete_index_claim():
    with pytest.raises(EngineError,match='source_references_missing'):
        Network.from_xml(b'<osm><way id="1"><nd ref="99"/><nd ref="100"/><tag k="highway" v="residential"/></way></osm>',source())

def encode(points):
    result=''; last_lat=last_lon=0
    for lon,lat in points:
        la,lo=round(lat*1e6),round(lon*1e6)
        for delta in (la-last_lat,lo-last_lon):
            value=~(delta<<1) if delta<0 else delta<<1
            while value>=32:
                result+=chr((32|(value&31))+63);value>>=5
            result+=chr(value+63)
        last_lat,last_lon=la,lo
    return result

def prepare(n=None, **overrides):
    n=n or network()
    shape=encode(((72.82,21.18),(72.821,21.18),(72.822,21.18)))
    trace={'shape':shape,'admins':[{'country_code':'IN','state_code':'GJ'}], 'edges':[
        {'id':100,'way_id':10,'begin_shape_index':0,'end_shape_index':1,'length':0.104,'drive_on_right':False,'end_node':{'admin_index':0,'time_zone':'Asia/Kolkata'}},
        {'id':101,'way_id':10,'begin_shape_index':1,'end_shape_index':2,'length':0.104,'drive_on_right':False,'end_node':{'admin_index':0}}]}
    args=dict(network=n, profile='motor_scooter', graph_sha256=n.dataset.graph_sha256, route_shape=shape, trace=trace,
              origin=Point(72.82,21.18), destination=Point(72.822,21.18), calculated_at=NOW,
              terminal=TerminalContext(Point(72.822,21.18),'IN','GJ',False,'Asia/Kolkata',n.dataset.admin_sha256,n.dataset.timezone_sha256,'verified_polygon_contains'))
    args.update(overrides)
    return prepare_route(**args)

def test_native_context_zero_response_admin_index_and_terminal_polygon_provenance():
    r=prepare()
    assert isinstance(r, PreparedRoute)
    assert r.terminal.provenance == 'verified_polygon_contains'
    assert r.length_m > 208

def test_missing_terminal_timezone_is_withheld_without_verified_geometry():
    r=prepare(terminal=None)
    assert r.reason == 'terminal_context_missing'

def test_strict_walk_cannot_reassign_a_way_or_change_route_shape():
    assert prepare(route_shape=encode(((72.82,21.181),(72.822,21.181)))).reason == 'trace_shape_mismatch'
    n=network('<node id="4" lat="21.1800005" lon="72.82"/><node id="5" lat="21.1800005" lon="72.822"/><way id="20"><nd ref="4"/><nd ref="5"/><tag k="highway" v="residential"/></way>')
    assert prepare(n).reason == 'strict_path_ambiguous'

def fix(i,lon=72.8202,seconds=0,**kwargs):
    params=dict(identity='fix-'+str(i),sequence=i,captured_at=NOW+timedelta(seconds=seconds),point=Point(lon,21.18),accuracy_m=3.0)
    params.update(kwargs)
    return Fix(**params)

def test_three_consistent_fixes_give_full_current_step_conservative_distance():
    route=prepare(); state=MatchState.empty(route,'opaque-generation-1')
    for i,lon in enumerate((72.8202,72.82027,72.82034),1):
        result=match_position(route,network(),state,fix(i,lon,i-1),NOW+timedelta(seconds=i-1),'opaque-generation-1')
        state=result.state
    assert result.reason is None
    assert result.evidence.remaining_road_m >= 208
    assert result.evidence.kind == 'engineering_road_distance'
    assert result.evidence.expires_at == NOW+timedelta(seconds=7)

@pytest.mark.parametrize('change,reason',[
    ({'accuracy_m':None},'fix_accuracy_invalid'),({'accuracy_m':float('nan')},'fix_accuracy_invalid'),
    ({'captured_at':NOW-timedelta(seconds=6)},'fix_stale'),({'captured_at':NOW+timedelta(seconds=1)},'fix_future'),
    ({'point':Point(72.83,21.19)},'off_route'),
])
def test_bad_fix_never_retains_positive_history(change,reason):
    route=prepare(); state=MatchState.empty(route,'g')
    result=match_position(route,network(),state,fix(1,**change),NOW,'g')
    assert result.reason==reason
    assert result.evidence is None and not result.state.history

def test_parallel_private_deck_withholds_even_if_native_class_cannot_drive_it():
    n=network('<node id="4" lat="21.18009" lon="72.82"/><node id="5" lat="21.18009" lon="72.822"/><way id="20"><nd ref="4"/><nd ref="5"/><tag k="highway" v="service"/><tag k="access" v="private"/><tag k="bridge" v="yes"/></way>')
    route=prepare(n);state=MatchState.empty(route,'g')
    result=match_position(route,n,state,fix(1,accuracy_m=12),NOW,'g')
    assert result.reason=='competing_road_ambiguous'

def test_duplicate_out_of_order_wrong_binding_and_wrong_graph_are_withheld():
    n=network(); route=prepare(n);state=MatchState.empty(route,'g')
    first=match_position(route,n,state,fix(1),NOW,'g')
    assert match_position(route,n,first.state,fix(1),NOW,'g').reason=='fix_replayed_or_out_of_order'
    assert match_position(route,n,first.state,fix(2,captured_at=NOW-timedelta(seconds=1)),NOW,'g').reason=='fix_replayed_or_out_of_order'
    assert match_position(route,n,first.state,fix(2),NOW,'wrong').reason=='binding_mismatch'
    assert match_position(route,Network(n.dataset.__class__(**{**n.dataset.__dict__,'graph_sha256':'e'*64}),dict(n.nodes),dict(n.ways),n.restrictions),state,fix(1),NOW,'g').reason=='dataset_mismatch'

def test_node_via_no_turn_and_via_way_restrictions_cannot_disappear():
    more='<node id="4" lat="21.181" lon="72.822"/><node id="5" lat="21.182" lon="72.822"/><way id="20"><nd ref="3"/><nd ref="4"/><tag k="highway" v="residential"/></way><way id="30"><nd ref="4"/><nd ref="5"/><tag k="highway" v="residential"/></way>'
    no_turn='<relation id="100"><member type="way" ref="10" role="from"/><member type="node" ref="3" role="via"/><member type="way" ref="20" role="to"/><tag k="type" v="restriction"/><tag k="restriction" v="no_right_turn"/></relation>'
    via_way='<relation id="101"><member type="way" ref="10" role="from"/><member type="way" ref="20" role="via"/><member type="way" ref="30" role="to"/><tag k="type" v="restriction"/><tag k="restriction" v="no_straight_on"/></relation>'
    assert network(more+no_turn).check_turns((10,20),'auto')=='turn_restricted'
    assert network(more+via_way).check_turns((10,20,30),'motor_scooter')=='turn_restricted'
    assert network(more+via_way).check_turns((10,20),'motor_scooter') is None

def test_route_starting_in_middle_of_only_via_way_is_unresolved():
    extra='<node id="4" lat="21.181" lon="72.822"/><way id="20"><nd ref="3"/><nd ref="4"/><tag k="highway" v="residential"/></way><relation id="100"><member type="way" ref="10" role="from"/><member type="way" ref="20" role="via"/><member type="way" ref="99" role="to"/><tag k="type" v="restriction"/><tag k="restriction" v="only_straight_on"/></relation>'
    assert network(extra).check_turns((20,),'auto')=='turn_restriction_unresolved'

def test_failed_fix_withdraws_previous_ready_and_restarts_continuity():
    n=network();route=prepare(n);state=MatchState.empty(route,'g')
    for i,lon in enumerate((72.8202,72.82027,72.82034),1):
        r=match_position(route,n,state,fix(i,lon,i-1),NOW+timedelta(seconds=i-1),'g');state=r.state
    assert r.evidence
    bad=match_position(route,n,state,fix(4,seconds=3,point=Point(72.84,21.19)),NOW+timedelta(seconds=3),'g')
    assert bad.evidence is None and bad.state.history==()
    resumed=match_position(route,n,bad.state,fix(5,72.8205,4),NOW+timedelta(seconds=4),'g')
    assert resumed.reason=='continuity_pending'

def test_crossing_segment_with_both_endpoints_outside_import_still_competes():
    n=network('<node id="4" lat="21.18" lon="72.70"/><node id="5" lat="21.18" lon="72.95"/><way id="20"><nd ref="4"/><nd ref="5"/><tag k="highway" v="service"/></way>')
    assert 20 in {s.way_id for s in n.nearby(Point(72.821,21.18),10)}

def test_three_fix_identity_reuse_is_withheld_even_with_larger_sequence():
    n=network();route=prepare(n);state=MatchState.empty(route,'g')
    for i,lon in enumerate((72.8202,72.82027),1):
        r=match_position(route,n,state,fix(i,lon,i-1),NOW+timedelta(seconds=i-1),'g');state=r.state
    assert match_position(route,n,state,fix(3,72.82034,2,identity='fix-1'),NOW+timedelta(seconds=2),'g').reason=='fix_replayed_or_out_of_order'

def test_only_turn_via_way_prefix_cannot_exit_from_middle():
    more='<node id="4" lat="21.181" lon="72.822"/><node id="5" lat="21.182" lon="72.822"/><node id="6" lat="21.181" lon="72.823"/><way id="20"><nd ref="3"/><nd ref="4"/><tag k="highway" v="residential"/></way><way id="30"><nd ref="4"/><nd ref="5"/><tag k="highway" v="residential"/></way><way id="40"><nd ref="4"/><nd ref="6"/><tag k="highway" v="residential"/></way><relation id="100"><member type="way" ref="10" role="from"/><member type="way" ref="20" role="via"/><member type="way" ref="30" role="to"/><tag k="type" v="restriction"/><tag k="restriction" v="only_straight_on"/></relation>'
    assert network(more).check_turns((10,40),'auto')=='turn_restricted'

def test_native_shuttle_train_way_is_indexed_as_competitor_but_not_drivable():
    n=network('<node id="4" lat="21.18003" lon="72.82"/><node id="5" lat="21.18003" lon="72.822"/><way id="20"><nd ref="4"/><nd ref="5"/><tag k="route" v="shuttle_train"/></way>')
    assert 20 in {s.way_id for s in n.nearby(Point(72.821,21.18),10)}
    assert n.access(20,'auto',True)=='road_class_unresolved'

def recorded_short_path(previous=True,rival=False,reverse=False):
    # Actual licensed source coordinates near a recorded native short segment.
    nodes='<node id="1" lat="21.1864632" lon="72.8559856"/><node id="2" lat="21.1868675" lon="72.8571511"/><node id="3" lat="21.186871" lon="72.8571613"/>'
    refs='<nd ref="1"/>' if previous else ''
    xml='<osm>'+nodes+'<way id="10">'+refs+'<nd ref="2"/><nd ref="3"/><tag k="highway" v="secondary"/><tag k="oneway" v="yes"/></way>'
    if rival:
        xml+='<node id="4" lat="21.1865817" lon="72.8573315"/><way id="20"><nd ref="4"/><nd ref="2"/><tag k="highway" v="residential"/><tag k="oneway" v="yes"/></way>'
    n=Network.from_xml((xml+'</osm>').encode(),source());a=Point(72.857151,21.186867);b=Point(72.857161,21.186871)
    if reverse:a,b=b,a
    shape=encode(((a.lon,a.lat),(b.lon,b.lat)))
    trace={'shape':shape,'admins':[{'country_code':'IN','state_code':'GJ'}],'edges':[{'id':100,'way_id':10,'begin_shape_index':0,'end_shape_index':1,'length':.001,'drive_on_right':False,'end_node':{'admin_index':0}}]}
    terminal=TerminalContext(b,'IN','GJ',False,'Asia/Kolkata',n.dataset.admin_sha256,n.dataset.timezone_sha256,'verified_polygon_contains')
    return prepare_route(network=n,profile='auto',graph_sha256=n.dataset.graph_sha256,route_shape=shape,trace=trace,origin=a,destination=b,calculated_at=NOW,terminal=terminal)

def test_polyline6_short_segment_cannot_be_confused_with_adjacent_source_segment():
    assert isinstance(recorded_short_path(),PreparedRoute)

def test_polyline6_source_proof_does_not_claim_a_nearby_merging_road_but_endpoint_stays_ambiguous():
    # Tight source proof resolves the segment; endpoint/GPS competition stays conservative.
    assert recorded_short_path(rival=True).reason=='endpoint_ambiguous'

def test_recorded_partial_short_edge_preserves_oneway_orientation():
    assert recorded_short_path(reverse=True).reason=='wrong_direction'

@pytest.mark.parametrize('captured,reason',[(NOW+timedelta(microseconds=1),'fix_future'),(NOW-timedelta(seconds=5),'fix_stale')])
def test_freshness_gate_has_no_future_skew_or_zero_validity_interval(captured,reason):
    n=network();route=prepare(n);state=MatchState.empty(route,'g')
    assert match_position(route,n,state,fix(1,captured_at=captured),NOW,'g').reason==reason
