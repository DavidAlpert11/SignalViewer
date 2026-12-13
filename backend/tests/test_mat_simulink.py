"""CC14: Simulink's Structure with time is named as the model names it; MATLAB objects are said, not dropped."""
import numpy as np
import scipy.io as sio

from svcore.mat_loader import load_mat


def test_structure_with_time_named_by_its_label(tmp_path):
    t1, t2 = np.linspace(0, 10, 1001), np.linspace(0, 10, 101)
    p = tmp_path / "sim.mat"
    sio.savemat(p, {"ctrl": {"time": t1, "signals": {"values": np.sin(t1), "label": "u"}},
                    "plant": {"time": t2, "signals": {"values": np.c_[np.cos(t2), np.sin(t2)], "label": "pos",
                                                       "blockName": "model/Plant"}},
                    "scope": {"time": t2, "signals": {"values": t2, "blockName": "model/Scope 1"}},
                    "tout": t1})
    run, skipped = load_mat(str(p), "sim.mat")
    names = set(run.signals)
    assert {"ctrl.u", "plant.pos[1]", "plant.pos[2]", "scope.Scope_1"} <= names, names
    assert len(run.signals["plant.pos[1]"].time) == 101 and len(run.signals["ctrl.u"].time) == 1001   # own rates
    assert not any(".signals." in n for n in names)


def _two_outports(tmp_path):
    """Simulink's Structure with time for a model with two root outports: yout.signals is a 1x2 struct array."""
    t = np.linspace(0, 5, 501)
    sig = np.zeros((1, 2), dtype=[("values", object), ("dimensions", object), ("label", object), ("blockName", object)])
    sig[0, 0] = (np.ones((501, 1)), np.array([[1.0]]), "u", "hw/Out1")
    sig[0, 1] = (np.sin(t).reshape(-1, 1), np.array([[1.0]]), "y", "hw/Out2")
    yout = np.zeros((1, 1), dtype=[("time", object), ("signals", object), ("blockName", object)])
    yout[0, 0] = (t.reshape(-1, 1), sig, "hw")
    p = tmp_path / "hw_sim2.mat"
    sio.savemat(p, {"tout": t.reshape(-1, 1), "yout": yout})
    return p, t


def test_structure_with_time_several_outports(tmp_path):
    """B1 (student review): every outport of a 1xN signals struct array is loaded, named by its label."""
    p, t = _two_outports(tmp_path)
    run, skipped = load_mat(str(p), "hw_sim2.mat")
    assert {"yout.u", "yout.y"} <= set(run.signals), set(run.signals)
    assert np.allclose(run.signals["yout.y"].data, np.sin(t))
    assert not skipped


def test_structure_array_without_labels_keeps_its_index(tmp_path):
    t = np.linspace(0, 1, 11)
    sig = np.zeros((1, 2), dtype=[("values", object)])
    sig[0, 0] = (t * 2,)
    sig[0, 1] = (t * 3,)
    p = tmp_path / "s.mat"
    sio.savemat(p, {"yout": {"time": t, "signals": sig}})
    run, _ = load_mat(str(p), "s.mat")
    assert {"yout(1)", "yout(2)"} <= set(run.signals) or \
        {"yout.signals(1).values", "yout.signals(2).values"} <= set(run.signals), set(run.signals)


def test_label_with_commas_names_each_column(tmp_path):
    """N7: one signals struct with N x 2 values and label "u,y" -> yout.u, yout.y."""
    t = np.linspace(0, 1, 11)
    p = tmp_path / "hw_sim.mat"
    sio.savemat(p, {"yout": {"time": t, "signals": {"values": np.c_[t, 2 * t], "label": "u,y"}}})
    run, _ = load_mat(str(p), "hw_sim.mat")
    assert {"yout.u", "yout.y"} <= set(run.signals), set(run.signals)
    assert np.allclose(run.signals["yout.y"].data, 2 * t)


def test_cell_array_of_vectors(tmp_path):
    t = np.linspace(0, 1, 11)
    cells = np.empty((1, 2), dtype=object)
    cells[0, 0], cells[0, 1] = t * 2, t * 3
    p = tmp_path / "c.mat"
    sio.savemat(p, {"t": t, "data": cells})
    run, _ = load_mat(str(p), "c.mat")
    assert {"data{1}", "data{2}"} <= set(run.signals), set(run.signals)


def test_v73_structure_with_time_several_outports(tmp_path):
    """B1 in a v7.3 (HDF5) file: a struct array's fields are datasets of references into #refs#."""
    import h5py
    t = np.linspace(0, 5, 501)
    p = tmp_path / "hw73.mat"

    def char(g, name, text):
        d = g.create_dataset(name, data=np.array([[ord(c)] for c in text], dtype=np.uint16))
        d.attrs["MATLAB_class"] = np.bytes_(b"char")
        return d

    with h5py.File(p, "w") as f:
        refs = f.create_group("#refs#")
        yout = f.create_group("yout")
        yout.attrs["MATLAB_class"] = np.bytes_(b"struct")
        yout.create_dataset("time", data=t.reshape(1, -1))
        sig = yout.create_group("signals")
        sig.attrs["MATLAB_class"] = np.bytes_(b"struct")
        vals, labs = [], []
        for k, (lab, v) in enumerate((("u", np.ones_like(t)), ("y", np.sin(t)))):
            vals.append(refs.create_dataset(f"v{k}", data=v.reshape(1, -1)).ref)
            labs.append(char(refs, f"l{k}", lab).ref)
        rt = h5py.ref_dtype
        sig.create_dataset("values", data=np.array(vals, dtype=rt).reshape(2, 1), dtype=rt)
        sig.create_dataset("label", data=np.array(labs, dtype=rt).reshape(2, 1), dtype=rt)
    run, skipped = load_mat(str(p), "hw73.mat")
    assert {"yout.u", "yout.y"} <= set(run.signals), set(run.signals)
    assert np.allclose(run.signals["yout.y"].data, np.sin(t))
