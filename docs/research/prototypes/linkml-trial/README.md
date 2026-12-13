# LinkML trial

This directory reproduces the `linkml-trial` step of the
[schema authoring plan](../../../plans/schema-authoring.md). The results and the
answers to the trial questions are in the
[schema languages research](../../schema-languages.md#linkml-trial-results).

| File | Contents |
| --- | --- |
| [plan.linkml.yaml](plan.linkml.yaml) | The plan schema written in LinkML. Nothing binds it. |
| [compare.py](compare.py) | Validates the plan records and targeted cases against `plan.yaml` and a generated schema |

LinkML is not a ubiq dependency. Install it in its own environment, generate the
JSON Schema, and compare, from the repository root:

```sh
python3 -m venv /tmp/linkml && /tmp/linkml/bin/pip install linkml==1.12.1
/tmp/linkml/bin/gen-json-schema --top-class Plan --closed \
  docs/research/prototypes/linkml-trial/plan.linkml.yaml > /tmp/plan.generated.json
.venv/bin/python docs/research/prototypes/linkml-trial/compare.py /tmp/plan.generated.json
```

The last line of the output counts the cases on which the two schemas agree.
