// Orval transformer: drop the operations that answer with server-sent events.
//
// OpenAPI cannot describe an event stream, so a generated function for the
// chat's send/edit/regenerate/resume/connect endpoints would be wrong. They are
// called by `features/chat/agent/chat-agent.ts` (AG-UI), not through Orval. A
// tag filter is not enough: they share the `Conversations` tag with ordinary
// endpoints.
const dropStreams = (spec) => {
  for (const [path, item] of Object.entries(spec.paths ?? {})) {
    for (const [method, operation] of Object.entries(item)) {
      const streams = Object.values(operation.responses ?? {}).some(
        (response) => response.content && "text/event-stream" in response.content,
      );
      if (streams) delete item[method];
    }
    if (Object.keys(item).length === 0) delete spec.paths[path];
  }
  return spec;
};

export default dropStreams;
