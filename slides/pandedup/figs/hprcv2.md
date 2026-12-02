# HPRCv2 benchmark figures

`hprcv2.py` reads measured values from `hprcv2.tsv` and renders both k values from the shared `hprcv2.dot` template.

Regenerate the figures from this directory with:

```sh
python3 hprcv2.py --k 31 hprcv2-k31.svg
python3 hprcv2.py --k 63 hprcv2-k63.svg
```

The `hprcv2-tigs/` SVGs are the small captions embedded in the graph. The measured values in `hprcv2.tsv` are the source for numeric labels.
