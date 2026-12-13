## Summarize the PDF and the requirements csv
- summarize the `./requirements/<Request for Proposals>.pdf` and `<other applicable doc>`
- write both to `./requirements/summary.md`.  Make sure to have a section called `key_dates` and `functional requirements`

## Provide a detailed market analysis
- Research competitors that matches the RFP requirements
  - write the comparison in tabular format: `name`, `features`, `pros`, `cons` 
  - sorted by strongest to weakest
  - add a section to show the features listed in the RFP that are existed in the COTS that we should have

## Propose a solution
- Review the functional requirements from the `requirements/summary.md`
- Use the `solutions/samples/technical_proposed_solutions.md` as a guide
- Propose a comprehensive solution to satisfy all functional requirements (`/solutions/proposed_solutions.md`)
- The technology stack is as follows but not limited to (propose alternative if needed): Spring boot, React, Tailwind, Docker, Postgres, keycloak
- This module is a part of the three applications for the city of loveland (website, legislative, and resident services)
- each module **will run independently**.  They are connected via `adapters`
- Use the following architecture as a guide when designing the solution

## Design a Postgres Database schema
- Propose a Postgres schema to support all functions listed in `solution/proposed_solutions.md` section `11. Requirement-by-requirement design traceability`
- The app is Springboot4 with UI React Tailwind barebone service as scaffolding.
- All the foundation schemas (Flyway) are under `src/main/resources/db/migration`
- If needed the new proposed schema can add more fields or associate to these schemas to expand to support the requirements
- Save the proposed schema to `solutions/V6_<appName>_schema.postgres`
- We will use this schema to generate the application

## Create a comprehensive gap_analysis.md
- Review the `solutions/technical_proposed_solution.md`
- Review our current generated code `src` and `ui`
- Identify and list missing features from our code base
- Create a detailed `./solutions/gap_analysis.md`
- Write a step-by-step what needs be changed into `./solutions/todo.md`

## Implement the following `todo.md` tasks
- the following are examples that are copied from the `todo.md`
```
- [ ] **0.1 Inventory deployed schema.** For every environment, record `flyway_schema_history` (version, checksum). Decide whether V1–V6 can still be revised in place (no environment applied them) or whether all changes must be forward migrations. *Done when:* a written decision is checked in.
- [ ] **0.2 Fix proposal references.** Update `technical_proposed_solution.md` and `postgresql_schema.md`: replace `V3__uw_irb_schema.sql` / `uw_irb` with V1–V6 / `uw_reviewboard`. Fix the version comments in `application.yml` (lines 27 and 39–40, which describe V1–V7 contents that do not match the files).
```

## Provide an example so we can generate it in the code generator
- Make sure to create subdirectory under `solutions/codegen_examples` and use `examples/1.1_path_binding` as a `guide`
  - add sample code if applicable
  - the diff file before an after changes are made if applicable
  - A python script to apply changes if applicable
  - A README.me to describe the problem, solution and the process of making changes


