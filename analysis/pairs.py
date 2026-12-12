"""The single rule which decides whether two saved runs form a publishable A/B pair.

The matrix runner uses it inside the VM and the summary uses it again on the copied files, so a pair
which Compare refused, or whose files were mixed up afterwards, can never reach a result table.
"""
from measurement.tv3_provider import compare_measured

PROVENANCE = ('workload_config_hash', 'network_config_hash', 'network_session_id', 'profile', 'windows')


def run_problem(run, profile, identity):
    job, telemetry = run['job'], run['telemetry']
    result = job.get('result') or {}
    if job.get('state') != 'succeeded' or result.get('profile') != profile:
        return f'run {job.get("job_id")} is not a succeeded profile {profile} run'
    if result.get('load_sustained') is not True or result.get('windows', {}).get('measurement_window_complete') is not True:
        return f'run {job["job_id"]} did not sustain its load for the whole measurement window'
    if telemetry.get('data_status') != 'ready' or telemetry.get('run_id') != job['job_id']:
        return f'run {job["job_id"]} has no link telemetry of its own'
    if result.get('network_session_id') != identity['network_session_id'] or telemetry['data'].get('boot_id') != identity['boot_id']:
        return f'run {job["job_id"]} belongs to another testbed session or VM boot'
    return None


def pair_problem(compare, run_a, run_b, identity):
    """Why this pair must not be published, or None. run_x: {'job': ..., 'telemetry': ...} as saved from the API."""
    for run, profile in ((run_a, 'A'), (run_b, 'B')):
        problem = run_problem(run, profile, identity)
        if problem:
            return problem
    jobs = (run_a['job'], run_b['job'])
    results = [job['result'] for job in jobs]
    if not results[0].get('workload_config_hash') or any(results[0].get(key) != results[1].get(key)
                                                         for key in ('workload_config_hash', 'hash_schema_version')):
        return 'the two runs used different workloads'
    if not isinstance(compare, dict) or compare.get('data_status') != 'ready':
        error = (compare or {}).get('error') or {}
        return f'Compare is not ready: {error.get("code")}: {error.get("message")}'
    if compare.get('input_provenance') != {job['job_id']: {key: job['result'][key] for key in PROVENANCE} for job in jobs}:
        return 'Compare describes other runs'
    try:
        expected = compare_measured(*jobs, run_a['telemetry'], run_b['telemetry'])
    except (ValueError, KeyError, TypeError) as error:
        return f'the saved measurements do not form a pair: {error}'
    if compare.get('data') != expected['data']:
        return 'Compare differs from the saved measurements'
    return None
