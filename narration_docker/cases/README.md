Empty on purpose. `POST /narrate {"case_id": ...}` reads test cases from the folder mounted here; the applications send
the whole case instead, so nothing needs to be mounted. To look cases up by ID, start with
`TEST_CASES=/path/to/app/test-cases ./start_docker.sh`.
