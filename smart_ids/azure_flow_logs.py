"""Lecture locale des exports JSON Azure Network Watcher VNet Flow Logs."""
import ipaddress
import json
import re
from dataclasses import dataclass

import pandas as pd

MAX_BYTES = 20 * 1024 * 1024
COUNTER_MAX = 2**63 - 1
FLOW_COLUMNS = ['timestamp', 'src_ip', 'dst_ip', 'src_port', 'dst_port', 'protocol',
                'direction', 'state', 'packets', 'bytes', 'return_packets', 'return_bytes']
DIAGNOSTIC_COLUMNS = ['file', 'record', 'tuple', 'status', 'reason', 'rule', 'raw']


@dataclass
class ImportResult:
    flows: pd.DataFrame
    diagnostics: pd.DataFrame


def required_list(parent, key):
    if not isinstance(parent, dict) or not isinstance(parent.get(key), list):
        raise ValueError(f'Liste {key} absente ou invalide.')
    return parent[key]


def unsigned(value, maximum):
    if not re.fullmatch(r'[0-9]{1,19}', value) or int(value) > maximum:
        raise ValueError('Entier manquant ou hors limites.')
    return int(value)


def normalize_mac(value):
    if not isinstance(value, str) or not re.fullmatch(
            r'(?:[0-9a-fA-F]{12}|[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}|'
            r'[0-9a-fA-F]{2}(?:-[0-9a-fA-F]{2}){5})', value.strip()):
        raise ValueError('Adresse MAC invalide.')
    return value.strip().lower().replace(':', '').replace('-', '')


def parse_tuple(raw, version, networks):
    if not isinstance(raw, str):
        raise ValueError('Tuple texte requis.')
    fields = raw.split(',')
    if len(fields) != {4: 13, 5: 16}[version]:
        raise ValueError('Nombre de champs incompatible avec la version.')
    epoch, source, dest, sport, dport, protocol, direction, state, encryption = fields[:9]
    if direction not in {'I', 'O'} or state not in {'B', 'C', 'E', 'D'} or not encryption:
        raise ValueError('Direction, état ou champ de chiffrement invalide.')
    src, dst = ipaddress.ip_address(source), ipaddress.ip_address(dest)
    numeric_epoch = unsigned(epoch, COUNTER_MAX)
    # Microsoft publie des exemples en secondes (10 chiffres) et en ms (13).
    if len(epoch) not in {10, 13}:
        raise ValueError('Horodatage UNIX attendu en secondes ou millisecondes.')
    timestamp = pd.to_datetime(numeric_epoch, unit='ms' if len(epoch) == 13 else 's', utc=True)
    if state in {'B', 'D'}:
        return None, 'Début sans mesure exploitable' if state == 'B' else 'Flux refusé'
    if version == 5 and any(fields[13:]):
        return None, 'Métadonnées Private Link/NAT hors périmètre'
    src_in, dst_in = (any(address in net for net in networks) for address in (src, dst))
    if src_in == dst_in:
        return None, 'Flux interne ou hors périmètre'
    if (direction == 'O') != src_in:
        return None, 'Direction Azure incompatible avec les CIDR'
    packets, size, reverse_packets, reverse_size = (unsigned(v, COUNTER_MAX) for v in fields[9:13])
    return (timestamp, str(src), str(dst), unsigned(sport, 65535), unsigned(dport, 65535),
            unsigned(protocol, 255), 'outbound' if src_in else 'inbound', state,
            packets, size, reverse_packets, reverse_size), ''


def import_files(files, lab_cidrs, mac_address):
    networks = [ipaddress.ip_network(cidr, strict=True) for cidr in lab_cidrs]
    if not networks or any(net.prefixlen == 0 for net in networks):
        raise ValueError('Définir les CIDR explicites des hôtes du laboratoire.')
    mac = normalize_mac(mac_address)
    rows, diagnostics, seen = [], [], set()
    total_bytes = 0
    for filename, payload in files:
        try:
            if len(payload) > MAX_BYTES:
                raise ValueError('Fichier supérieur à 20 Mio.')
            records = required_list(json.loads(payload.decode('utf-8-sig')), 'records')
        except (ValueError, RecursionError) as exc:
            diagnostics.append((filename, None, None, 'invalide', str(exc), None, None))
            continue
        for record_index, record in enumerate(records, 1):
            try:
                if not isinstance(record, dict):
                    raise ValueError('Objet de journal attendu.')
                version = record.get('flowLogVersion')
                if record.get('category') != 'FlowLogFlowEvent' or type(version) is not int or version not in {4, 5}:
                    raise ValueError('Format VNet Flow Logs v4/v5 requis.')
                if normalize_mac(record.get('macAddress')) != mac:
                    diagnostics.append((filename, record_index, None, 'exclu', 'Autre MAC', None, None))
                    continue
                groups = []
                for acl in required_list(record.get('flowRecords'), 'flows'):
                    for group in required_list(acl, 'flowGroups'):
                        tuples = required_list(group, 'flowTuples')
                        groups.append((group.get('rule'), tuples))
            except ValueError as exc:
                diagnostics.append((filename, record_index, None, 'invalide', str(exc), None, None))
                continue
            tuple_index = 0
            for rule, tuples in groups:
                for raw in tuples:
                    tuple_index += 1
                    try:
                        row, reason = parse_tuple(raw, version, networks)
                        status = 'exclu'
                        if row is not None:
                            if row in seen:
                                reason = 'Doublon dans le lot'
                            else:
                                if total_bytes + row[9] + row[11] > COUNTER_MAX:
                                    raise ValueError('Volume cumulé hors limites.')
                                total_bytes += row[9] + row[11]
                                rows.append(row)
                                seen.add(row)
                                status = 'retenu'
                    except (ValueError, OverflowError) as exc:
                        status, reason = 'invalide', str(exc)
                    diagnostics.append((filename, record_index, tuple_index, status, reason,
                                        rule, raw if isinstance(raw, str) else None))
    return ImportResult(pd.DataFrame(rows, columns=FLOW_COLUMNS),
                        pd.DataFrame(diagnostics, columns=DIAGNOSTIC_COLUMNS))
