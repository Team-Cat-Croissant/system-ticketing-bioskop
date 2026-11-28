import time


def drain(root, tasks):
    deadline = time.monotonic() + 5
    while tasks.busy and time.monotonic() < deadline:
        root.update()
        time.sleep(0.005)
    assert not tasks.busy, "Worker GUI tidak selesai dalam batas waktu tes."
    root.update()
