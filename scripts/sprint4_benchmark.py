"""Run the published aggregate and itemized cases through the normal project import and report routes."""

import argparse
import io
import json
from pathlib import Path
import tempfile
import sys

from app import app
from plant_projects import database, snapshot
from tea_engine import plant, project_exchange

OUT = Path("validation_reports/sprint4")
SCALES = (
    (10000, (3.4,13,2.3,7.7),25,53.7,(10,.6,2.5,2.1,.1,.1,3.7),19.1,3.521),
    (30000, (9,23.1,4.2,13.5),49.8,91.8,(30,1.8,7.5,6.4,.2,.1,6),52,2.798),
    (60000, (17,37.1,5.1,20.9),80.1,140.9,(60,3.6,15,13.9,.4,.2,7.7),100.8,2.557),
)
# SI Table S3, USD per listed group at 10,000 tonnes/year. No allocation to individual tags.
GROUPS = (
    ("R-1","Reactor",161600,434800), ("F-1","Vessel",18500,126600),
    ("B-1","Blower",22300,32600), ("HX-1/HX-2","Heat exchanger",19500,98400),
    ("P-1","Pump",4700,37200), ("C-1/C-2","Distillation column",6375700,12976300),
    ("P-2/P-3","Pump",8500,63300), ("R-2","Reactor",148800,428600),
    ("C-4","Distillation column",396100,1608300), ("D-1","Vessel",17300,107800),
    ("HX-3/HX-4","Heat exchanger",19400,96800), ("P-4/P-5/P-6","Pump",12800,91500),
    ("C-3/C-5","Distillation column",2429400,7527700), ("P-7/P-8","Pump",8600,50600),
    ("V-1/V-2","Pump",117489,236044),
)
NAMES = ("p-cresol","hydrogen","peroxide solution","steam","cooling water","electricity","fixed costs")
CATEGORIES = ("Raw materials","Raw materials","Raw materials","Steam","Cooling water","Electricity","Overheads")
BLOCKS = ("Hydrogenation","Ketone purification","Oxidation and recycle","MCL purification")


def independent_npv(price, kg, cap, opex, working):
    # Independent year-end DCF. Fixed 5-year GDS 150% DB half-year fractions derived by hand.
    npv = -cap
    fractions = (.15,.255,.1785,.1666,.1666,.0833)
    for year in range(1,31):
        margin = price * kg * (.75 if year == 1 else 1) - opex
        allowance = (cap - working) * (fractions[year-1] if year <= 6 else 0)
        net = margin - .35 * max(0, margin - allowance)
        if year == 30:
            net += working
        npv += net / 1.15**year
    return npv


def build(case, track):
    feed,blocks,installed,tci,costs,opex,msp = case
    # SI S1 stream 19 product and S2 operating hours. Same yield at other scales is an assumption.
    kg = 9.945 * 128.17 * 8000 * feed / 10000
    basis = dict(name=f"Cresol MCL {feed} t/y - Track {track}",currency="USD",year=2017,basis="greenfield",
                 owner="Literature benchmark", location="Published economic basis",product_unit="kg MCL",capacity=kg,
                 hours=8000,basis_notes="SI S1 stream 19, 9.945 kmol/h; calculated molar mass 128.17 kg/kmol. "
                 "Constant yield assumed for larger scales.",exclusions="Scope residual from Table 2; split of indirect costs unavailable.",
                 data_status="user supplied")
    project = dict(basis=plant.design_basis(basis),equipment=[],capital=[],operating=[],finance=None)
    def capital(key,cat,amount,source):
        project["capital"].append(plant.capital_entry(dict(line_id=key,category=cat,amount=amount,
                                                           source=source,boundary="ISBL",tag="")))
    if track == "A":
        capital("installed","Installed equipment block",installed*1e6,"Table 2 aggregate, no ISBL/OSBL allocation reported; ISBL is a holding category.")
    else:
        for i,(tag,family,purchase,amount) in enumerate(GROUPS):
            block = BLOCKS[0 if i<5 else 1 if i<7 else 2 if i<12 else 3]
            project["equipment"].append(plant.equipment_entry(dict(tag=tag,type=family,area=block,
                subtype="decanter" if tag=="D-1" else "",sizing="externally calculated",specification="Published equipment group",
                material="Unspecified",conditions="See supporting stream table",source="SI Table S3, p. S4",
                scope_notes=f"Historical installed package; group purchase USD {purchase}", mode="historical reference",
                scope="installed package",boundary="ISBL",quantity=1,unit_cost=amount,source_year=2017,
                source_currency="USD",source_location="Published basis",escalation=1,fx=1)))
    capital("additional","Other capital",round(tci*.95*1e6) - round(installed*1e6),"Derived once from published TCI less 5% working capital and published installed total.")
    for key,cat,value in zip(NAMES,CATEGORIES,costs):
        project["operating"].append(plant.operating_entry(dict(line_id=key,category=cat,behavior="fixed" if key=="fixed costs" else "variable",
            area="Plant",tag="",quantity=1,quantity_unit="annual aggregate",rate=value*1e6,source="Main paper Table 3 component")))
    project["finance"]=plant.assumptions(dict(product_price=msp,baseline_revenue=0,working_capital=tci*.05e6,
        residual=0,depreciable_capital=round(tci*.95*1e6) - (round(installed*1e6)-sum(g[3] for g in GROUPS) if track=="B" else 0),
        contingency=0,tax=35,utilization=100,discount=15,years=30,construction=1,startup_months=3,
        depreciation_method="150% DB 5y half-year",price_basis="real"))
    return project


def vacuum_screen(client, library, output):
    from tea_engine.correlations import install
    basis = {k: v for k, v in build(SCALES[0], "A")["basis"].items() if v is not None and not isinstance(v, dict)}
    token = app.extensions["local_projects_token"]
    route = client.post("/projects/",data=dict(basis, name="Track C vacuum candidates",token=token)).location
    project = route.split("/")[-1]
    rows = []
    for name,driver,revision in (("ejector",3.2,1),("liquid-ring",1250,2)):
        model = json.loads((library/(name+".json")).read_text("utf8"))
        with app.app_context(), database() as db:
            install(db,project,model)
            key = db.execute("SELECT id FROM correlation_versions WHERE project=? AND library=?",
                             (project,model["library"])).fetchone()[0]
        form = dict(token=token,revision=revision,group="equipment",type="Pump",tag=name,
                    subtype=model["subtype"],material=model["material"],sizing="externally calculated",
                    specification="SI pp. S8-S9",conditions="SI S4 vacuum service",mode="correlation",
                    quantity=1,scope="purchase only",boundary="ISBL",scope_notes="FOB only",area="MCL purification",
                    driver_unit=model["unit"],driver_value=driver,source_location="Historical US basis",
                    fx=1,escalation=562.1/567,adjustment_basis="SI p. S9, CE 562.1 divided by 567",
                    correlation_id=key)
        response=client.post(route,data=form)
        if name=="ejector":
            assert response.status_code==303
            with app.app_context(), database() as db:
                _,data=snapshot(db,project)
            adjusted=data["calculated"]["equipment"][0]["extended"]
            assert abs(adjusted - 3058) < 2
        else:
            assert response.status_code==422 and b"supported range" in response.data
            adjusted=None
        rows.append(dict(family=name,driver=driver,unit=model["unit"],minimum=model["minimum"],
                         maximum=model["maximum"],purchase_2017=adjusted,status=response.status_code))
    (output/"track-C-10000.json").write_text(json.dumps(rows,indent=2))
    (output/"track-C-10000.html").write_bytes(client.get(route+"/revisions/2/report").data)


def run(output=None, vacuum_library=None):
    output = OUT if output is None else output
    library = OUT if vacuum_library is None else vacuum_library
    output.mkdir(exist_ok=True,parents=True)
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        app.config.update(LOCAL_PROJECTS=True,PROJECT_DB=Path(tmp)/"bench.sqlite3")
        client = app.test_client()
        if all((library / (name + ".json")).is_file() for name in ("ejector", "liquid-ring")):
            vacuum_screen(client, library, output)
        else:
            print("Track C unavailable: approved local vacuum models are required.", file=sys.stderr)
        for case in SCALES:
            for track in (("A","B") if case[0]==10000 else ("A",)):
                project = build(case,track)
                payload = json.dumps(project_exchange.package(project),indent=2)
                stem = f"track-{track}-{case[0]}"
                (output/(stem+".json")).write_text(payload,encoding="utf8")
                response = client.post("/projects/import",data=dict(token=app.extensions["local_projects_token"],
                    project_file=(io.BytesIO(payload.encode()),"inputs.json")))
                assert response.status_code==303,response.get_data(as_text=True)
                with app.app_context(), database() as db:
                    _,data=snapshot(db,response.location.split("/")[-1])
                result=data["calculated"]
                report=client.get(response.location+"/revisions/1/report")
                assert report.status_code==200
                (output/(stem+".html")).write_bytes(report.data)
                kg=project["basis"]["capacity"]
                msp=result["finance"]["minimum_price"]
                cap=result["capex"]["total"]
                residual=independent_npv(msp,kg,cap,result["opex"],case[3]*.05e6)
                assert abs(residual)<.01, residual
                results.append(dict(track=track,feed=case[0],installed=(case[2]*1e6 if track=="A" else sum(x["extended"] for x in result["equipment"])),
                    published_installed=case[2]*1e6,tci=cap,published_tci=case[3]*1e6,opex=result["opex"],
                    published_opex=case[5]*1e6,msp=msp,published_msp=case[6],kg=kg,
                    published_block_sum=sum(case[1])*1e6, independent_npv=residual))
    (output/"benchmark-results.json").write_text(json.dumps(results,indent=2),encoding="utf8")
    print(json.dumps(results,indent=2))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--vacuum-library", type=Path)
    options = parser.parse_args()
    run(options.output, options.vacuum_library)
