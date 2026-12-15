# Defense materials

Built from the result files, so the numbers always match the evaluations. Run from the repo root.

```bash
# notebook with outputs (needs the local data/ folder)
uv run --project packages/qazaq_nlp --with nbformat==5.11.1 --with nbclient==0.11.0 \
    --with ipykernel==7.4.0 python research/defense/make_notebook.py
# 10 slides
uv run --no-project --with python-pptx==1.0.2 python research/defense/make_slides.py
```

- `shala_qazaq.ipynb` opens and runs top to bottom. It prints counts and public or invented
  examples only, never team messages.
- `shala_qazaq.pptx` is built locally and is not in git.

Before presenting: run the final test (`docs/final-project.md`) and add its numbers.
