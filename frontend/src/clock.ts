/* What a clock's time is, with no imports (i18n and the formatter both read it): seconds since 1970 in 2000 .. 2100 - as the
   server's time_axis.clock_start. */
export const CLOCK_LO = 946684800, CLOCK_HI = 4102444800;
/** a clock time as it is written, alone or isolated for a Hebrew sentence */
export const CLOCK_TEXT = /^[\u2066\u2068]?(\d{4}-\d{2}-\d{2} )?\d{2}:\d{2}:\d{2}(\.\d+)?\u2069?$/;
/** the unit a sentence writes after seconds */
export const SECONDS_UNIT = "(?: |\\u00a0)(?:s|שניות|שנ[׳']|ש[׳'])(?![\\w\\u05d0-\\u05ea])";
