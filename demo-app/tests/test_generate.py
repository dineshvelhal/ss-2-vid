import time

import pytest
import ss2vid
from video_helpers import CONFIG, EDIT_PAGE, GENERATE_PAGE, open_page, projects, texts  # noqa: F401

from lib.render_jobs import RenderJobs, get_jobs


def wait(jobs, seconds=60):
    end = time.time() + seconds
    while jobs.latest().status == "running":
        assert time.time() < end, "the render took too long"
        time.sleep(0.05)
    return jobs.latest()


def long_config():
    return CONFIG + "      - { duration: 120 }\n"


def test_job_finishes_with_result(projects):
    config = projects()
    jobs = RenderJobs()
    assert jobs.latest() is None
    jobs.start(config)
    job = wait(jobs)
    assert job.status == "done" and job.fraction == 1.0 and job.result.video == config.parent / "demo.mp4"


def test_second_start_is_refused_while_running(projects):
    config = projects(text=long_config())
    jobs = RenderJobs()
    jobs.start(config)
    with pytest.raises(RuntimeError, match="already"):
        jobs.start(config)
    jobs.cancel()
    wait(jobs)


def test_cancel_keeps_the_old_video(projects):
    config = projects(text=long_config())
    video = config.parent / "demo.mp4"
    video.write_bytes(b"old")
    jobs = RenderJobs()
    jobs.start(config)
    jobs.cancel()
    assert wait(jobs).status == "cancelled" and video.read_bytes() == b"old"


def test_failure_is_kept_as_a_message(projects):
    config = projects()
    (config.parent / "a.png").unlink()
    jobs = RenderJobs()
    jobs.start(config)
    job = wait(jobs)
    assert job.status == "failed" and "a.png was not found" in job.error


def test_unexpected_failure_does_not_leave_the_job_running(projects, monkeypatch):
    def broken(*args, **kwargs):
        raise MemoryError("no memory")
    monkeypatch.setattr(ss2vid, "render", broken)
    jobs = RenderJobs()
    jobs.start(projects())
    assert wait(jobs).status == "failed"


def test_generate_button_makes_a_video(projects):
    projects()
    at = open_page(GENERATE_PAGE)
    assert not at.get("video")
    at.button(key="generate").click().run()
    assert not at.exception
    wait(get_jobs())
    at.run()
    assert not at.exception and at.get("video") and len(at.get("download_button")) == 2 and at.success


def test_page_shows_progress_and_cancel_while_running(projects):
    projects(text=long_config())
    at = open_page(GENERATE_PAGE)
    at.button(key="generate").click().run()
    assert at.progress and at.button(key="generate").disabled
    at.button(key="cancel").click().run()
    wait(get_jobs())
    at.run()
    assert not at.exception and "cancelled" in texts(at).lower() and not at.button(key="generate").disabled


def test_guest_sees_video_but_no_generate_button(projects):
    config = projects()
    ss2vid.render(ss2vid.load(config))
    at = open_page(GENERATE_PAGE, "GUEST")
    assert not at.exception and at.get("video") and not any(b.key == "generate" for b in at.button)


def test_out_of_date_video_is_pointed_out(projects):
    import os
    config = projects()
    ss2vid.render(ss2vid.load(config))
    assert "out of date" not in texts(open_page(GENERATE_PAGE))
    later = time.time() + 60
    os.utime(config, (later, later))
    assert "out of date" in texts(open_page(GENERATE_PAGE))


def test_config_errors_disable_generating(projects):
    projects(text=CONFIG.replace("effect:", "efect:"))
    at = open_page(GENERATE_PAGE)
    assert not at.exception and at.error and at.button(key="generate").disabled


def test_change_during_generating_makes_the_video_out_of_date(projects):
    config = projects(text=CONFIG + "      - { duration: 20 }\n")
    at = open_page(GENERATE_PAGE)
    at.button(key="generate").click().run()
    while get_jobs().latest().stage != "pictures":
        time.sleep(0.02)
    project = ss2vid.load(config)
    project.set_text(1, None, "title", "Changed meanwhile")
    project.save()
    assert get_jobs().latest().status == "running"
    assert wait(get_jobs()).status == "done"
    at.run()
    assert "out of date" in texts(at)
    get_jobs.clear()  # as after restarting the app
    assert "out of date" in texts(open_page(GENERATE_PAGE))


def test_replaced_screenshot_with_an_old_date_makes_the_video_out_of_date(projects):
    import os
    config = projects()
    at = open_page(GENERATE_PAGE)
    at.button(key="generate").click().run()
    wait(get_jobs())
    at.run()
    assert "out of date" not in texts(at)
    os.utime(config.parent / "a.png", (1_000_000_000, 1_000_000_000))
    at.run()
    assert "out of date" in texts(at)


def test_unsaved_edits_are_pointed_out(projects):
    projects()
    at = open_page(EDIT_PAGE)
    at.text_input[0].set_value("Not saved").run()
    at.switch_page(GENERATE_PAGE).run()
    assert not at.exception and "unsaved" in texts(at)
