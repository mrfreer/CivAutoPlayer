"""Bounded diagnostic reducer. Temporal association is not proof of causation."""
from collections import Counter


class Trace:
    def __init__(self):
        self.native_turn = None
        self.last_input = None
        self.first_anomaly = None
        self.turn_anomaly = None
        self.counts = Counter()

    def observe(self, row):
        kind = row['type']
        sequence = row['sequence']
        if kind == 'game_clock' and row.get('native_turn') != self.native_turn:
            self.native_turn = row.get('native_turn')
            self.turn_anomaly = None
            self.last_input = None
        if kind == 'input_intent':
            self.last_input = sequence
        if kind == 'input_sent':
            self.counts['keyboard_inputs_sent'] += 1
        anomaly = (kind in {'state_decode_error', 'observation_missing', 'control_error',
                            'input_retry_stalled', 'route_edge_rejected', 'idle_stall'}
                   or kind == 'ui_wait_result' and row.get('changed') is False
                   or kind == 'action_result' and row.get('status') != 'verified'
                   or row.get('verified') is False or row.get('confirmed') is False)
        if kind == 'action_result':
            self.counts['production_' + row['status']] += 1
        if kind == 'ui_wait_result' and not row.get('changed'):
            self.counts['ui_wait_timeouts'] += 1
        if anomaly:
            evidence = dict(sequence=sequence, type=kind, native_turn=self.native_turn,
                            preceding_input_sequence=self.last_input,
                            details={k: row[k] for k in ('error','reason','purpose','source_line','status','key') if k in row})
            self.first_anomaly = self.first_anomaly or evidence
            self.turn_anomaly = self.turn_anomaly or evidence
            self.counts['anomaly_events'] += 1
        return dict(native_turn=self.native_turn, preceding_input_sequence=self.last_input,
                    earliest_turn_anomaly=self.turn_anomaly,
                    relationship='temporal_only_cause_requires_postcondition_evidence')

    def summary(self):
        return dict(version=1, counts=dict(self.counts), earliest_observed_anomaly=self.first_anomaly,
                    interpretation='Earliest recorded divergence, not a proven root cause; recovered anomalies remain visible.')
