// API timestamps include offsets. The browser supplies the visitor's zone,
// including the daylight-saving rule for the date of the event.
const clock = new Intl.DateTimeFormat(undefined, {
  year: 'numeric',
  month: 'short',
  day: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  timeZoneName: 'short',
})

export function localTime(timestamp: string) {
  return clock.format(new Date(timestamp))
}
