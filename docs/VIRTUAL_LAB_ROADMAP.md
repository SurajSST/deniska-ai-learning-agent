# Deniska Virtual Laboratory

## Current prototype

The first interactive lab experience is served at `/virtual-lab`. It is a self-contained HTML/CSS/JavaScript page served by the existing FastAPI application and static asset mount.

The scene is a responsive, perspective-styled 2D laboratory (not a full 3D/WebGL world). Learners can filter by subject and grade, enter a virtual workbench, advance through experiment stages, adjust selected model variables, collect observations, and inspect a result panel.

### Included simulations

| Subject | Grade | Practical model |
|---|---:|---|
| Chemistry | 11 | Distillation: vaporisation, condensation and collection |
| Chemistry | 11 | Solubility and crystallisation using an illustrative model |
| Chemistry | 12 | Volumetric analysis / titration endpoint using generic virtual liquids |
| Physics | 11 | Principle of moments |
| Physics | 11 | Ohm's law and an illustrative I–V relationship |
| Physics | 11 | Refraction and refractive-index estimate |
| Physics | 12 | Simple pendulum and the T²–length relationship |
| Biology | 11 | Microscope study of plant tissues |
| Biology | 11 | Flower morphology and floral whorls |
| Biology | 12 | Osmosis in a potato-tissue model |
| Biology | 12 | Stomatal distribution |
| Biology | 12 | Mitosis in a virtual onion-root-tip slide |

These are starter learning models, not a claim that the complete NEB practical list has been implemented. Model values are illustrative where stated. A virtual result is not a substitute for teacher-supervised practical assessment.

## Curriculum research and expansion backlog

The practical inventory should be maintained against the Curriculum Development Centre (CDC) curriculum and checked with the student's school, since schools may select from listed activities and teacher-designed alternatives.

### Chemistry

The CDC Grade 11–12 Chemistry curriculum includes laboratory-technique work such as separation, crystallisation and distillation; quantitative analysis such as solubility and viscosity measurements; and reaction, analysis and observation activities. Grade 12 includes volumetric analysis/titration, thermochemistry, kinetics, salt analysis, chromatography and pH-related practical work.

Safe next simulations to prioritise:
- Filtration and separation of an insoluble component (virtual-only)
- Fractional crystallisation as a phase/solubility model
- Solubility data collection and graphing
- Paper chromatography with virtual pigment bands and Rf calculation
- Generic acid–base titration with burette reading, endpoint detection and calculation
- pH indicator comparison with pre-generated virtual samples

Some curriculum-listed activities involve hazardous materials, gas generation, heating, or specialised reagents. They must not be converted into real-world instructions for unsupervised learners. Any such topic should remain a non-operational conceptual animation or be excluded.

### Physics

The CDC Grade 11 practical curriculum includes investigations around moments, friction, elasticity, thermal expansion, specific heat, thermal conductivity, glass-slab optics, refractive index, concave mirrors, Ohm's law and resistivity. Grade 12 includes simple pendulum, viscosity, diffraction, sonometer, resonance tube, potentiometer, magnetometer and semiconductor diode characteristics.

Next simulations:
- Vernier caliper, micrometer screw gauge and spherometer readings with least-count and uncertainty feedback
- Coefficient of friction with a force-versus-mass graph
- Young's modulus using a force–extension graph
- Linear expansion and specific heat data analysis
- Concave-mirror image-distance graph
- Resistivity from current/length data
- Viscosity and terminal-speed graph
- Diffraction grating, resonance tube and diode I–V curve

### Biology

The CDC Grade 11 Biology practical activities include plant-cell/tissue slides, mitosis, plant identification and floral morphology, specimen identification and other observation-based work. Grade 12 includes T.S. study of monocot/dicot roots and stems, mitosis, osmosis, plasmolysis, stomatal distribution, transpiration, respiration, food tests and model-based anatomy.

Next simulations:
- Monocot/dicot root and stem cross-section microscope viewer
- Plasmolysis and osmosis visual model
- Transpiration comparison and data table
- Respiration model with observation recording
- Virtual food-test colour interpretation (no real reagent recipe)
- Specimen identification using labelled 3D/2D models

## Engineering notes

- Keep the initial experience dependency-free: local HTML, CSS, JavaScript and inline SVG/CSS scene art. The current Content Security Policy blocks third-party scripts and styles.
- Add a real 3D engine only after a performance and mobile-device test. A low-poly WebGL scene can be a later enhancement; the current 2D scene is designed to work on phones.
- Keep experiment definitions data-driven so each new practical can reuse the same catalog, scene, action, observation and result framework.
- Each experiment should declare: curriculum source, grade, subject, objective, apparatus, virtual materials, steps, state variables, expected observations, result calculation, common mistakes and learning explanation.
- Add unit tests for formulas and expected results before expanding each simulation.
- Do not represent a simulated reading as a real measurement. Clearly label generated values and assumptions.
- Save progress only to the signed-in learner's own account after an explicit save action; do not store sensitive information in browser local storage.

## Curriculum references

- CDC, Secondary Education Curriculum 2076, Chemistry (Grades 11–12), practical portion and sample experiments: https://giwmscdnone.gov.np/media/pdf_upload/Secondary%20Education%20Curriculum%2C%202076%20Grade%2011-12%20Part%204%20%28Optional%20Subject%29_nakk29a.pdf
- CDC, Secondary Education Curriculum 2076, Physics (Grades 11–12), practical courses: https://giwmscdnone.gov.np/media/pdf_upload/Secondary%20Education%20Curriculum%2C2076%20Grade%2011-12%20Part%202%20%28Optional%20Subject%29_25lxbj8.pdf
- CDC, Secondary Education Curriculum 2076, Biology (Grades 11–12), practical activities: https://giwmscdnone.gov.np/media/pdf_upload/Secondary%20Education%20Curriculum%2C2076%20Grade%2011-12%20Part%203%20%28Optional%20Subject%29_va9njcf.pdf

The current implementation is a first, interactive prototype. It does not yet include full drag-and-drop apparatus placement, persistent learner records, full 3D rendering, or the complete curriculum catalogue.
