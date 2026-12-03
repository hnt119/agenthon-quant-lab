"""Describe the versioned closed-pilot result structure; semantic checks live in checker."""
import json
from pathlib import Path
from corrected_analysis import VERSION,COMMIT,DEFAULT_BUNDLE

def infer(values):
    groups={}
    for value in values:
        kind='null' if value is None else 'boolean' if type(value) is bool else 'number' if type(value) in (int,float) else 'string' if isinstance(value,str) else 'array' if isinstance(value,list) else 'object'
        groups.setdefault(kind,[]).append(value)
    branches=[]
    for kind,items in sorted(groups.items()):
        node={'type':kind}
        if kind=='object':
            keys=sorted(set().union(*(x.keys() for x in items)))
            node.update(properties={key:infer([x[key] for x in items if key in x]) for key in keys},required=sorted(set.intersection(*(set(x) for x in items))),additionalProperties=False)
        elif kind=='array':
            elements=[x for array in items for x in array]
            node['items']=infer(elements) if elements else {}
        branches.append(node)
    return branches[0] if len(branches)==1 else {'anyOf':branches}

def main():
    root=DEFAULT_BUNDLE;result=json.loads((root/'corrected-result.json').read_text());schema=infer([result]);schema.update({'$schema':'https://json-schema.org/draft/2020-12/schema','title':'Financial source v3 corrected public result, version1','description':'Closed-pilot structural schema. The callable checker additionally enforces all96 source, grade, final-rule, pricing and denominator invariants.'})
    for key,value in [('schema','financial-source-corrected-result-v1'),('analysis_version',VERSION),('source_commit',COMMIT)]:schema['properties'][key]={'const':value}
    for key,count in [('assignments',96),('rows',8),('original_rows',8),('comparisons',6),('classification_changes',1)]:schema['properties'][key].update(minItems=count,maxItems=count)
    (root/'corrected-result.schema.json').write_text(json.dumps(schema,indent=2)+'\n')
if __name__=='__main__':main()
