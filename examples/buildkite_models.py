from django_orm.db import models


class BuildLog(models.Model):
    job_id = models.UUIDField(primary_key=True)
    build_id = models.UUIDField(db_index=True)
    organization = models.TextField()
    pipeline = models.TextField()
    build_number = models.PositiveIntegerField()
    branch = models.TextField()
    job_name = models.TextField()
    job_state = models.TextField()
    created_at = models.DateTimeField()
    content = models.TextField()

    class Meta:
        app_label = "buildkite_logs"
        db_table = "buildkite_job_log"
