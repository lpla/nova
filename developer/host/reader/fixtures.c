/* The host drives these inputs. The tested module has no demo code. */
#include "../../src/rolls.h"
#include <stdlib.h>
lens_info sim_lens;
int sim_ready=1, sim_dial=1, sim_mode=1;
void roll_demo(void) { abort(); } /* A test must read its rules from a virtual card. */
