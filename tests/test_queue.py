import unittest
from pathlib import Path

from batchqueue.queue import Job, JobQueue, State


def job(name):
    return Job(job_id=name, path=Path(f"/tmp/{name}.pdf"))


class QueueTest(unittest.TestCase):
    def test_jobs_come_out_in_the_order_they_went_in(self):
        queue = JobQueue()
        for name in ["a", "b", "c"]:
            queue.add(job(name))
        self.assertEqual([queue.next_job().job_id for _ in range(3)], ["a", "b", "c"])

    def test_an_empty_queue_hands_back_nothing(self):
        self.assertIsNone(JobQueue().next_job())

    def test_the_same_file_is_not_queued_twice(self):
        queue = JobQueue()
        self.assertTrue(queue.add(job("a")))
        self.assertFalse(queue.add(job("a")))
        self.assertEqual(len(queue), 1)

    def test_a_retry_goes_to_the_back_of_the_line(self):
        queue = JobQueue()
        for name in ["a", "b", "c"]:
            queue.add(job(name))
        first = queue.next_job()
        queue.requeue(first)
        self.assertEqual(queue.order(), ["b", "c", "a"])

    def test_a_new_job_starts_pending(self):
        self.assertEqual(job("a").state, State.PENDING)

    def test_a_retry_counts_the_attempt(self):
        item = job("a")
        item.retry()
        self.assertEqual(item.attempts, 1)
        self.assertEqual(item.state, State.PENDING)


if __name__ == "__main__":
    unittest.main()
