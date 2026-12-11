let uniqueChannelCounter = 0;

export function uniqueChannelName(base) {
  uniqueChannelCounter += 1;
  return `${base}-${uniqueChannelCounter}-${Math.random().toString(36).slice(2, 7)}`;
}

export function removeChannelSafely(client, channel) {
  let removal;
  try {
    removal = client.removeChannel(channel);
  } catch (error) {
    console.warn("Could not remove realtime channel.", error);
    return;
  }
  Promise.resolve(removal).then((status) => {
    if (status !== "ok") console.warn("Realtime channel removal returned an unexpected status.", status);
  }, (error) => console.warn("Could not remove realtime channel.", error));
}