FROM ubuntu:latest
LABEL authors="dezgu"

ENTRYPOINT ["top", "-b"]