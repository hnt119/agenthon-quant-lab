"""Compact principal exhibit; registered acceptance and stdlib diagnostic stay separate."""
import argparse
import json
from pathlib import Path
from corrected_analysis import DEFAULT_BUNDLE,load,file_digest,require

def build(bundle=DEFAULT_BUNDLE):
    bundle=Path(bundle);result=load(bundle/'corrected-result.json');diagnostic=load(bundle.parent/'stdlib-feasibility-v1.json');assignments={(x['model'],x['method'],x['case']):x for x in result['assignments']};rows=[]
    for item in result['rows']:
        row={k:item[k] for k in ('model','method','scheduled','attempted','eligible','verified_correct','repairs','preserved','new_errors','missing_finals','invalid_programs')}
        row['resources']={k:v['complete_total'] for k,v in item['resources'].items()};rows.append(row)
    numerical=[]
    require(diagnostic['provider_calls']==0 and diagnostic['new_model_observations']==0 and diagnostic['host_candidate_execution'] is False,'Diagnostic execution scope mismatch')
    for program in diagnostic['programs']:
        original=assignments[program['model'],program['method'],program['case']]
        require(original['source_sha256']==program['source_sha256'] and not original['corrected_final_grade']['execution_pass'],'Exact rejected-source membership mismatch')
        require(program['unchanged_program'] and program['controls']['original_interface_still_rejects'] and program['controls']['unreviewed_changed_hash_rejected'],'Diagnostic source controls failed')
        require(program['protected_public_tests']['passed'] and program['independent_public_statement_pass'] and all(x['passed'] for x in program['independent_public_examples']) and program['held_out_grade']['all_pass'],'Diagnostic numerical checks failed')
        require(program['controls']['baseline_hidden']['all_pass']==program['starting_correct'],'Diagnostic baseline control mismatch')
        numerical.append(dict(model=program['model'],method=program['method'],case=program['case'],family=program['family'],starting_correct=program['starting_correct'],source_sha256=program['source_sha256'],registered_interface_accepted=False,protected_public_suite_pass=True,public_examples_passed=len(program['independent_public_examples']),held_passed=program['held_out_grade']['passed'],held_total=program['held_out_grade']['total'],numerical_diagnostic_pass=program['diagnostic_whole_program_pass'],minimal_admission=program['additive_policy']))
    require(len(numerical)==4 and len({x['source_sha256'] for x in numerical})==4,'Expected four distinct diagnostic sources')
    require(sum(x['held_total'] for x in numerical)==33 and sum(x['public_examples_passed'] for x in numerical)==12,'Diagnostic denominators differ')
    return dict(schema='quant-lab-financial-source-corrected-exhibit-v1',analysis_version=result['analysis_version'],source_commit=result['source_commit'],official_acceptance_totals=result['corrected_totals'],official_acceptance_rows=rows,registered_primary=next(x for x in result['comparisons'] if x['registered_primary']),unchanged_source_numerical_diagnostic=numerical,diagnostic_summary=dict(programs=4,protected_public_suites_passed=4,public_examples_passed=12,held_passed=33,held_total=33),notes=dict(correction='Written final rule applied to all 96; one retained native final becomes eligible. Original recorded analysis remains available.',official_acceptance='Requires the original frozen source interface plus public and held numerical checks.',diagnostic='Offline post-hoc exact-source feasibility under four minimal hash-bound admissions. These four numerical passes do not rewrite official acceptance or establish full-domain correctness.',cost='Existing calls/resources unchanged; no model calls for correction or diagnostic.'),evidence_sha256={name:file_digest(bundle/name) for name in ('corrected-result.json','final-rule-evidence.json','retained-docker-regrade.json','../capture.json.gz','../replay.json','../stdlib-feasibility-v1.json')})

def main():
    p=argparse.ArgumentParser();p.add_argument('--bundle',default=str(DEFAULT_BUNDLE));p.add_argument('--output',required=True);args=p.parse_args();result=build(args.bundle);Path(args.output).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
