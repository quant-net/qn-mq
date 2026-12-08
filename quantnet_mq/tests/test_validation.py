import os
import json
from quantnet_mq.schema.models import agentRegister, agentRegisterResponse
from quantnet_mq.schema.models import QNode, MNode, BSMNode, OpticalSwitch

TEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__),
                                          "../schema/examples"))

QNODES = ["q.json",
          "topology/conf_lbnl-q.json",
          "topology/conf_ucb-q.json",
          "topology/conf_calibration-alice.json"]

BSMNODES = ["bsm.json",
            "topology/conf_lbnl-bsm.json",
            "topology/conf_ucb-bsm.json"]

MNODES = ["m.json",
          "topology/conf_lbnl-m.json",
          "topology/conf_ucb-m.json",
          "topology/conf_calibration-bob.json"]

SWITCHES = ["switch.json",
            "topology/conf_lbnl-switch.json",
            "topology/conf_ucb-switch.json"]


class TestValidation:

    def get_file_json(self, f):
        with open(f, "r") as file:
            data = json.load(file)
        return data

    def test_qnodes(self):
        for ex in QNODES:
            print(f"\n--- {ex} ---")
            fname = os.path.join(TEST_PATH, ex)
            node = self.get_file_json(fname)
            obj = QNode(**node)
            print(obj.serialize())

    def test_bsmnodes(self):
        for ex in BSMNODES:
            print(f"\n--- {ex} ---")
            fname = os.path.join(TEST_PATH, ex)
            node = self.get_file_json(fname)
            obj = BSMNode(**node)
            print(obj.serialize())

    def test_mnodes(self):
        for ex in MNODES:
            print(f"\n--- {ex} ---")
            fname = os.path.join(TEST_PATH, ex)
            node = self.get_file_json(fname)
            obj = MNode(**node)
            print(obj.serialize())

    def test_switches(self):
        for ex in SWITCHES:
            print(f"\n--- {ex} ---")
            fname = os.path.join(TEST_PATH, ex)
            node = self.get_file_json(fname)
            obj = OpticalSwitch(**node)
            print(obj.serialize())

    def test_register(self):
        fname = os.path.join(TEST_PATH, QNODES[0])
        node = self.get_file_json(fname)
        instance = {
            "cmd": "register",
            "agentId": "test",
            "payload": node
        }
        r = agentRegister(**instance)
        print(r.serialize())

    def test_response(self):
        instance = {
            "status": {
                "code": 200,
                "value": "OK"
            }
        }
        r = agentRegisterResponse(**instance)
        print(r.serialize())

    def test_topology_bilateral_channel_consistency(self):
        """Every multi-node topology example must have symmetric, type/wavelength-matched links."""
        topo_dir = os.path.join(TEST_PATH, "topology")
        groups = {
            "lbnl-ucb": [
                "conf_lbnl-q.json",
                "conf_lbnl-switch.json",
                "conf_lbnl-bsm.json",
                "conf_lbnl-m.json",
                "conf_ucb-q.json",
                "conf_ucb-switch.json",
                "conf_ucb-bsm.json",
                "conf_ucb-m.json",
            ],
            "calibration": ["conf_calibration-alice.json", "conf_calibration-bob.json"],
            "simplelink": ["conf_simplelink-alice.json", "conf_simplelink-bob.json"],
            "pingpong": ["conf_pingpong-alice.json", "conf_pingpong-bob.json"],
            "two-qnodes": ["conf-alice.json", "conf-bob.json"],
        }

        for group_name, filenames in groups.items():
            nodes = {}
            for fn in filenames:
                data = self.get_file_json(os.path.join(topo_dir, fn))
                node_id = data["systemSettings"]["ID"]
                channels = {str(ch["ID"]): ch for ch in data.get("channels", [])}
                nodes[node_id] = channels

            for node_id, channels in nodes.items():
                for ch_id, ch in channels.items():
                    nb = ch["neighbor"]
                    peer_id = nb["systemRef"]
                    peer_ch_id = str(nb["channelRef"])
                    id_ref = nb.get("idRef", "")

                    assert peer_id in nodes, f"[{group_name}] {node_id}:{ch_id} unknown neighbor {peer_id}"
                    assert peer_ch_id in nodes[peer_id], (
                        f"[{group_name}] {node_id}:{ch_id} missing peer channel {peer_id}:{peer_ch_id}"
                    )
                    peer_ch = nodes[peer_id][peer_ch_id]
                    peer_nb = peer_ch["neighbor"]

                    assert peer_nb["systemRef"] == node_id and str(peer_nb["channelRef"]) == ch_id, (
                        f"[{group_name}] {node_id}:{ch_id} -> {peer_id}:{peer_ch_id}, "
                        f"but reverse points to {peer_nb['systemRef']}:{peer_nb['channelRef']}"
                    )
                    assert {ch["direction"], peer_ch["direction"]} == {"in", "out"}, (
                        f"[{group_name}] {node_id}:{ch_id} direction {ch['direction']} conflicts "
                        f"with {peer_id}:{peer_ch_id} direction {peer_ch['direction']}"
                    )
                    assert ch["type"] == peer_ch["type"], (
                        f"[{group_name}] {node_id}:{ch_id} type {ch['type']} != "
                        f"{peer_id}:{peer_ch_id} type {peer_ch['type']}"
                    )
                    assert ch["wavelength"] == peer_ch["wavelength"], (
                        f"[{group_name}] {node_id}:{ch_id} wavelength {ch['wavelength']} != "
                        f"{peer_id}:{peer_ch_id} wavelength {peer_ch['wavelength']}"
                    )
                    if id_ref:
                        assert f":{peer_id}:" in id_ref and id_ref.endswith(f":{peer_ch_id}"), (
                            f"[{group_name}] {node_id}:{ch_id} idRef={id_ref} mismatch with {peer_id}:{peer_ch_id}"
                        )
                    if group_name == "lbnl-ucb":
                        assert ch.get("name") == f"channel_{ch_id}", (
                            f"[{group_name}] {node_id}:{ch_id} unexpected name {ch.get('name')}"
                        )

    def test_workspace_topology_mirrors_in_sync(self):
        """Mirror topology copies in qn-docker and quant-net-topology match canonical qn-mq JSON."""
        topo_dir = os.path.join(TEST_PATH, "topology")
        workspace = os.path.normpath(os.path.join(TEST_PATH, "..", "..", "..", ".."))
        lbnl_ucb = [
            "conf_lbnl-q.json",
            "conf_lbnl-switch.json",
            "conf_lbnl-bsm.json",
            "conf_lbnl-m.json",
            "conf_ucb-q.json",
            "conf_ucb-switch.json",
            "conf_ucb-bsm.json",
            "conf_ucb-m.json",
        ]
        mirrors = [
            (
                os.path.join(workspace, "quant-net-topology", "topologies", "lbnl-ucb"),
                lbnl_ucb,
            ),
            (
                os.path.join(workspace, "quant-net-topology", "topologies", "calibration"),
                ["conf_calibration-alice.json", "conf_calibration-bob.json"],
            ),
            (
                os.path.join(workspace, "quant-net-topology", "topologies", "simplelink"),
                ["conf_simplelink-alice.json", "conf_simplelink-bob.json"],
            ),
            (
                os.path.join(workspace, "quant-net-topology", "topologies", "pingpong"),
                ["conf_pingpong-alice.json", "conf_pingpong-bob.json"],
            ),
            (
                os.path.join(workspace, "quant-net-topology", "topologies", "two-qnodes"),
                ["conf-alice.json", "conf-bob.json"],
            ),
            (
                os.path.join(workspace, "qn-docker", "agent"),
                lbnl_ucb + [
                    "conf_simplelink-alice.json",
                    "conf_simplelink-bob.json",
                    "conf-alice.json",
                    "conf-bob.json",
                ],
            ),
        ]
        for mirror_dir, filenames in mirrors:
            if not os.path.isdir(mirror_dir):
                continue
            for fn in filenames:
                canon = self.get_file_json(os.path.join(topo_dir, fn))
                mirror = self.get_file_json(os.path.join(mirror_dir, fn))
                assert mirror == canon, f"Mirror drift detected: {os.path.join(mirror_dir, fn)}"
