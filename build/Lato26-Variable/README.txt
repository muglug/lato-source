Lato26 Variable — upstream Lato 3.100 with custom ss09

Default forms follow upstream Lato. Enable OpenType stylistic set ss09 to use
our tailed lowercase l, revised a and e, and their related forms and kerning.
ss09 also includes upstream's ss05 capital-I alternates, so it works alone.
Upstream's ss05 keeps its own forms; its tailed l gains spacing before
punctuation, J and the barred I.

Upstream: latofonts/lato-source, commit 83bd714f5.
Custom designs and spacing: Lato26 commit fe9eda744.
Build: python tools/47_build_upstream_ss05.py
License: SIL Open Font License 1.1; original authorship is retained.
